# Floppy Flipper - handoff

Where the work stands, for whoever picks it up next: what is on the branch,
what is in the browser build but not yet in the game, what is planned, and
what the owner has still to decide. Kept current as work lands; the plan
(`FLOPPY-FLIPPER-PLAN.md`) is the design record and the diary
(`FLOPPY-FLIPPER-DIARY.md`) how it was built. Last updated 2026-12-23,
after the help pages and the half-step scroll; nothing is in flight here.
**The engine is split since 96f758b7d** (the 640K session's work, FLIPPER-SPEC
84, 85): one shared engine in the package, each table's code in its `.FFT`;
Event Horizon's is `ffeh.asm`, `ffehp.inc`, `ffehf.inc`, `ffehd.inc`. File names
below may be those before it.

## Where things are

- **Branch:** `floppy-flipper` on `Elendilon/os8088`. No pull requests in
  this fork. More than one session pushes to it; fetch and merge, never
  force.
- **The game:** `apps/flipper/` (spine `flipper.asm`, engine `ffeng.asm`,
  video modules `ffvga.asm`, `ffcga.asm`, `ffherc.asm` with `ff6845.inc`,
  the window `ffshell.asm` / `ffshell.inc`). Contract: `docs/FLIPPER-SPEC.md`.
- **The table track:** `docs/plans/floppy-flipper/` - the host model
  (`sim/ffsim.py`, `sim/ffsim.js`), the art (`ehart.py`), prop strips
  (`sim/props.py`), the browser build (`sim/build_web.py` writes
  `sim/flipper.html`), and `sim/CHANGES.md`, which lists what an engine must
  port, newest first.
- **The table file:** `tools/fftable.py` builds `build/EVENTHZN.FFT` from
  the table track's files. `make flipperdisk` builds the game disks.
- **Tests:** `tests/flipper/ffe1.py` (launch, picture), `ffe2.py` (step
  trace, `--played`, `--camera`, `--frames`), `ffe6.py`, `ffe7.py` (music,
  palette, clips, words), `ffe8.py` (palette cycles), `ffe9.py` (the
  displays against a model), `ffe10.py` (attract), `ffocc.py` (the cover),
  `ffcam.py`, `ffe11.py` (help), `ffe12.py` (the half-steps), `ffe13.py` (lamp
  pairs). All are soak rows, one a card: `python3 tools/os88test.py soak -k
  'flipper-*' --marty-jobs 3`, 13 minutes. The game opens in attract: Enter starts a game. Host side:
  `sim/checks.py`, `sim/trace_check.js`, `sim/web_check.js`.
- **Browser build:** https://claude.ai/artifact/DnVbKFGitZDdUn2jaXs57c
  (the owner made it public; it is republished from `sim/flipper.html`).
- **Reports:** `docs/reports/FLIPPER-OCCLUSION-2026-12-22.md`,
  `docs/reports/FLIPPER-TABLE-FILE-2026-12-22.md`.

## The speed round (2026-12-23, last)

FLIPPER-SPEC 89 to 93: the VGA's module, the ring cards' rows ahead, the step, the
frame, the launch. 92.1 has the figures. In short: late frames at half refresh, both
tables and three cards, 98 of 4,608 before and 12 now; a strike's step 19.6k clocks to
14.8k with every value still the model's; Enter to the first frame 17.1 s to 8.2 s on a
CGA when the window has stood 20 s, 13.6 at once; back to the window 3.6 s to 0.5.

- **For the owner to look at:** the ball's roll is worked out another way (92.2), and the
  settings file is a new version, so old settings and best scores start again.
- **Proposed, not made:** two changes to the MODEL (FLIPPER-SPEC 91), one strike a
  frame for a ball lying on a flipper among them.
- The suite's flipper rows pass but `flipper-displays-herc`, red before the round and no
  worse. K640's 360KB disk is at 347 of 354 clusters.
- Not run: a real VGA, a real 6845, 86Box, kern_mega, an EGA.

## The round before (2026-12-23): help, half-steps, and the small things

On `floppy-flipper` at e89acf925. FLIPPER-SPEC 66, 67 and 68.

- **Help pages** (66): H opens the ten pages on every card, from attract, a
  ball in flight or a pause; about 1.3 s to the first page, one disk read. The
  spine runs them in a loop of its own, so the game cannot move under them.
- **The scroll in half-steps** (67) on CGA and Hercules, under the Fine scroll
  option (default on; the S key). CGA 87% of the images whose view moves;
  Hercules 93% of those below the chase's 28-line step, the chase left whole.
  A moving view lands one refresh (17, 20 ms) later than it did. The owner has
  been told and has not yet played it.
- **Attract** pans a whole row an image again: 6.8 s on CGA, 6.3 s on
  Hercules. The launch opens with the attract song.
- **The lamp pairs were shown wrong** on CGA and Hercules (3X lit painted 4X,
  5X and 6X the same, lock 1 and the first mode lamp) and are not now.
- **The checks are suite rows**, 35 of them. `ffe1.py` and `ffe2.py --played`
  used to exit 0 on a wrong picture; they exit 1.

| late frames of 768, half refresh, three runs | before the half-steps | with them |
|---|---|---|
| CGA | 2, 2, 2 | 4, 3, 5 |
| Hercules | 15, 12, 12 | 23, 17, 16 |
| VGA (one run) | 9 | 10 |

The 35 rows at e89acf925: 33 pass. Red: the displays on Hercules (known) and
one frame of the CGA's half-steps (the check's, below). After
the split (96f758b7d) the 640K session ran all 48: 45 passed, and the two of
those three that were not the known one pass now. `test-full` was run on it:
three gates had never met this game (host waits, pins, high memory) and are
registered or mended; the rest passed.

## What the game on this branch does (as of cec034f95, 2026-12-23)

Event Horizon plays on VGA, CGA (192 lines) and Hercules from one package.
**The engine matches the host model again**: the step trace is identical
over about 61,000 steps on each card (`tests/flipper/ffe2.py`).

Done and on the branch, with the FLIPPER-SPEC section that owns each:

- The model in the engine (58): the plunger's sixteen exact launches, nine
  poses, the ball riding the cap, the snap back; ball save once per real
  ball; the first top lane settles the skill shot; a ball that can go
  nowhere is thrown back. `tools/fftable.py`'s plunger stopgaps are gone.
- The skill-shot page on the lower display, and a touched plunger ending
  the launch clip (61).
- HORIZON targets standing and fallen on CGA and Hercules; locked balls
  drawn beside the black hole (62).
- Occlusion: a ball on the floor is drawn under the ramp's rails on all
  three cards (60), from the table track's cover layer.
- Attract mode (64): the game opens in it and returns to it 5 s after game
  over; `tests/flipper/ffe10.py` holds it to `sim/ATTRACT.md`.
- Fine scroll on by default (65); it only shows in the attract pan.
- The displays say what the game wants; both are kept current (55).
  Every other line is the display's default on all three cards.
- The table file in pixel order with one copy of the clips (56).
- Palette cycles on a clock (54); the DEAD ZONE camera (49).
- The desktop window (57): table list, picture, options, Play, About.
- The ramp's arrow centred to within two pixels of the mouth's middle.

Figures at e89acf925: engine part 52,796 bytes of 64KB, and **640K's test
engine 64,658 of 65,536**; table file head 20,700 of 21,504 bytes; VGA pose
store 144 of 147 lines; the 360KB disk about 327 of 354 clusters; a video
module's header has no room for a 19th verb; free memory at the first frame on a 640KB machine about
VGA 147KB, CGA 118KB, **Hercules 41KB**.

## The rounds before it

Every round has reported and every commit is on the branch. The whole-tree
pass (FLIPPER-SPEC 63, 2026-12-23), measured on MartyPC:

| | VGA | CGA | Hercules |
|---|---|---|---|
| step trace against the model | 61,300 steps matched | 61,114 | 60,928 |
| `ffe2.py --played`, half and every refresh | 0 wrong | 0 wrong | 0 wrong |
| `ffe2.py --camera`, top line not the rule's | 0 | 0 | 0 |
| `ffe1.py` | 0 wrong | 0 wrong | 0 wrong |
| `ffe7.py`, `ffe8.py` | pass | pass | pass |
| `ffe9.py` (the displays) | holds | holds | **10 images of 1,659 wrong** |
| late frames of 768, half refresh | **12** | 2 | 10 |
| launch, guest seconds | 19.3 | 14.4 | 16.9 |

`--played`, `--camera`, `ffe1`, `ffe7`, `ffe8` and the late frames were run
one merge before the tip (before the cover's two zones); the trace and
`ffe9` at the tip. NOT re-run after the sister session's 640K engine merge,
which made the engine a lazy part (Event Horizon's first launch of a
sitting fetches it: 2.8 s more on a CGA floppy, by that session's figure).

- **Occlusion is finished** (reported 2026-12-23, FLIPPER-SPEC 60.1 to
  60.7): built on all three cards, optimised, the map kept in two zones.
  It costs about 470 to 770 clocks a frame over a game; the look is 137
  clocks when the ball is outside the map's lines. A long image has no
  cover, so a ball can show over a rail for that one image. Free memory at
  the first frame: VGA 147KB, CGA 118KB, Hercules 41KB. Not done: the ring
  cards' covered blit was not sped up (a test per word should give back
  about a seventh); late frames with it on and off cannot be told from
  noise. Screenshots are remade by `python3 tests/flipper/ffocc.py --check`.
- **The three reds met at 813441d88 are settled**: the Hercules `ffe9`
  failure on nearly every image was the harness finding the field with
  fine scroll still on the glass; `ffe7`'s NO lines were an expectation
  older than the skill page; the CGA trace's missing head-on step did not
  reproduce. All three fixed or cleared in ec4fe7d2a.
- **Attract is finished** (reported 2026-12-23, FLIPPER-SPEC 64 and 65):
  `ffe10.py` holds on all three cards with nothing wrong and no late
  frame, a game ended with locked balls shows none in attract, and its
  frame idles 60 to 73%. Left as it is: a bar of the table's song plays at
  launch before the attract song (the fix is the song `ff_main` opens
  with); the test engine (`FFTEST=1`) does not open in attract, so attract
  is tested on the shipped engine only; `ffe1.py`'s `Game.start` turns
  fine scroll off for the older checks; a settings file already on a disk
  keeps fine scroll off.

If a round's report is missing, read `git log` and the FLIPPER-SPEC section
above for what it finished; nothing else of it exists.

## What is left to close (survey of 2026-12-23, at 49a9cb2f8)

Read from the plans, the model, the page and the game's code; nothing was run
for it. **The design brief asked for more than either version has**, so the
statement below that nothing of the browser build is missing is true and is
not the whole of it.

**In the design, in neither the browser build nor the game:**

- **The Singularity as decided** (brief 6.3, "Decided by the owner"): three
  locked probes released one at a time, the hole open, every jackpot lit. Built:
  100,000 points and the locks start again (`ffsim.py` `rules`).
- Spaghettification as a video mode (targets score 2,500 instead); an extra
  ball and the wormhole's mystery award; the moon as a jackpot target; a combo
  that says so; high-score entry; the bonus counted out (its sound and the extra
  ball's are in the file with no caller).
- A self-playing demo, and up to four players.

**In the window, greyed with nothing behind them:** balls a game, difficulty,
tilt sensitivity, camera, flipper keys.

**The browser build and the game differ, not by intent:**

- The hole's ring while a lock is lit: the page blinks it slowly, the game at the
  lamps' fast rate (`ffehf.inc`).
- The page queues up to four messages; the game's newest replaces the last.
- The page has no sound and no tilt warning, draws one moon pose, and loses a
  best score if Enter comes within the five seconds after a game ends.

**Proof that is thinner than it reads:** the step trace never runs modes 3, 4 or
5, a second or third lock, a tilt or a multiplier over 3. `ffe7.py` starts and
ends each mode; nothing checks their scoring in the game.

**Never run on:** kern_mega, an EGA (it gets the CGA's module; its own arm is not
begun), a real 5150, a real 6845 (which the default fine scroll rests on).

**To decide:** a compiled rules script, or each table's code in its own file
(what is built, FLIPPER-SPEC 85); whether and how the game ships
(`apps/RETIRED.txt` still says "not a game yet"; README and SPEC.md do not name it).

**To correct when the plans are closed:** the plan's status line and its story
boxes (most are done and unticked), the brief's status line, REUSE's, and
FLIPPER-SPEC 1 to 5, 11, 15 and 57.8 where they call built things missing.

## Not done

Nothing of the browser build is missing from the game, and nothing the owner
has asked for on Event Horizon is unbuilt.

**Faults and debts:**

- **Hercules `ffe9.py`: 9 to 15 images of 1,659 wrong, and the cause is one**
  (2026-12-23, `--dump`): every one is while the camera chases at 28 lines an
  image or the image or two after it (views 212 to 156 in wormhole B's clip, 460
  to 516 in a mode, 492 to 436 when one ends). Those images have seven scroll
  rows each and no idle time, so rows wait past the second the check gives, by
  5 to 8 images (0.2 to 0.3 s). Writing them by force was built once and taken
  out: the Hercules's late frames went from 8 to 15 (FLIPPER-SPEC 55). Leaving
  it is the recommendation; the row then wants images of a chase counted
  apart, as the arrival already is in words. The owner has not said. (The VGA
  had 4 images of 551 of the skill page two images behind before the
  half-steps were merged, and has none after.)
- **A lost key release under help, unexplained**: on the VGA, H's release was
  not seen in 7 of about 31 runs. Help no longer needs it (FLIPPER-SPEC 66), but
  a flipper Shift held as help opens and let go under it, its release lost,
  stays up until it is tapped.
- `ffe7.py --only refuse` (not a row) says the disk is touched by a refused
  launch: the reads are the window's part and picture coming back after the
  refusal, which the check is older than.
- **Two pins are debts** (`tests/pins.txt`, N): the engine, kept from game to
  game while the window is up, and the window's own part. Both look able to
  move; neither has been tried.
- Late frames vary by six or so from run to run of one build: compare several
  runs, never one.
- On CGA the ball's line was out of the view on 20 of 6,144 images, worst
  28 lines: the camera rule's own gap, not the port's.
- No trace script exercises a saved ball that is then locked; the CGA
  script has no lock.
- On CGA a lamp on the view's edge rows can show two poses for one
  refresh while the view scrolls (12 of 286 images).
- The window: 9.0 s to open against 7.0 before; coming back from a game
  2.3 to 3.4 s; the spine reads the engine's score through offsets taken
  off the engine's map (`build/fflink.inc`) where two words in the
  engine's header are the proper way; EGA not looked at; best scores are
  per disk; no scroll bar past 8 tables; a real game over has not been
  driven through it by a test.
- The camera's rule lets the ball's line leave the view for 8 to 10 frames
  in one staged case (the owner: least important).
- A ball rolling back down the ramp is on the floor's rules up to 12 units
  before it has re-crossed the sill (model; hidden by the cover's trim).
- Not run anywhere: kern_mega, EGA, a real 5150, 86Box after the last
  three rounds.

## Planned, not started

- Table rules as a compiled script (they are `ffrules.inc` by hand today).
- The EGA arm (86Box only).
- kern_mega arms and verification.
- The other tables. A sister session is taking a second table, 640K, to
  production under `docs/plans/floppy-flipper/k640/` with engine hooks of
  its own and FLIPPER-SPEC sections from 70 up; this document does not
  cover it.
- The window's attract picture, table scores across disks.
- The final test pass (the soak rows and `test-full`, once, at the end).

## Decided by the owner, for reference

DEAD ZONE camera; CGA at 192 lines; the four-notch plunger with several
launches a notch; ball save once per real ball; the bonus multiplier and
lit top lanes carry through the whole game; occlusion to be built and then
optimised; the window's direction; the upper display 8 pixels left; clips
hold the ball for their length. The plan's section 20 has each in the
owner's words. And on 2026-12-23: attract's pan about 6 s a pass; a ball served
after a lock is a new ball and has its save; a saved ball may have the skill
shot; the half-step scroll on the Hercules under the Fine scroll option ("Its
slower scrolling that stutters worse anyway"); the fault of Enter doing
nothing with a VGA's desktop at CGA has not come back since the window landed,
and is closed.

## Waiting on the owner

- The cover layer includes most of each flared ramp guide (the ball goes
  under them), which the brief had excluded.
- The Hercules pose store has room for three plunger poses, not nine.
- The skill page's additions: the aim marker, messages dropped while it is
  up.
- The palette is written just after the ball's box when the ball is at the
  top of the view; a card whose palette sparkles when written in the
  picture would show it in the top lines. Not seen on real hardware.
- The stopped play clocks during a hold, added without being asked.

## Picking the work up

1. `tools/session-sync.sh`, `make deps`, `make marty`, `make`, then
   `make flipperdisk`.
2. Engine rounds run one at a time in one tree (they share `build/`);
   table-track rounds can run beside them in a worktree, touching only
   `docs/plans/floppy-flipper/`.
3. After a table-track change: `python3 ehart.py`, `python3 sim/props.py`,
   `python3 sim/ffcover.py`, `python3 sim/ffattract.py`,
   `python3 sim/ffhelp.py --render`, `python3 sim/checks.py`,
   `python3 sim/make_trace.py 60000`, `node sim/trace_check.js`,
   `python3 sim/build_web.py`, `node sim/web_check.js`.
4. An engine round holds: the step trace over 60,000 steps on all three
   cards, `--played` 0 wrong, `--camera` 0 different,
   `ffe1.py` 0 wrong, `ffe7.py` and `ffe8.py` passing, late frames reported.
5. Traps met more than once: a heading in `sim/CHANGES.md` that starts with
   a number or "Part N" fails `tools/checkdocs.py`; test runs leave detached
   emulators (parent pid 1) that must be killed by pid; `docs/INDEX.md`
   must be regenerated after adding a file, and only sees tracked files.
