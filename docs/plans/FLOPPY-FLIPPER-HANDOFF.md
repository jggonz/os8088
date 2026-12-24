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
  (`sim/props.py`), the browser page (`web/`), and `sim/CHANGES.md`, which lists what an engine must
  port, newest first.
- **The table file:** `tools/fftable.py` builds `build/EVENTHZN.FFT` from
  the table track's files. `make flipperdisk` builds the game disks.
- **Tests:** `tests/flipper/ffe1.py` (launch, picture), `ffe2.py` (step
  trace, `--played`, `--camera`, `--frames`), `ffe6.py`, `ffe7.py` (music,
  palette, clips, words), `ffe8.py` (palette cycles), `ffe9.py` (the
  displays against a model), `ffe10.py` (attract), `ffocc.py` (the cover),
  `ffcam.py`, `ffe11.py` (help), `ffe12.py` (the half-steps), `ffe13.py` (lamp
  pairs), `fffin.py` (the finale), `ffhs.py` (scores and options), `ffstage.py` and
  `ffgaps.py` (staged states, coverage), `ffe18.py` (a whole game). All are soak rows, one a card: `python3 tools/os88test.py soak -k
  'flipper-*' --marty-jobs 3`, 13 minutes. The game opens in attract: Enter starts a game. Host side:
  `sim/checks.py`, `sim/trace_check.js`, `web/webcheck.js`.
- **Browser page:** https://claude.ai/artifact/DnVbKFGitZDdUn2jaXs57c, public, every
  table on one page (the owner, 2026-12-23: "Page can replace the public one").
  It is `docs/plans/floppy-flipper/web/site/`'s files as they are, ESCAPEMENT's too (the owner,
  2026-12-24: no second page for it), built by
  `web/mkpage.py` and checked by `web/webcheck.js`; `web/README.md` is how a table is
  added. The page before it was `sim/flipper.html`.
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
  frame idles 60 to 73%. Left as it is: the test engine (`FFTEST=1`) does not open in attract, so attract
  is tested on the shipped engine only; `ffe1.py`'s `Game.start` turns
  fine scroll off for the older checks; a settings file already on a disk
  keeps fine scroll off.

If a round's report is missing, read `git log` and the FLIPPER-SPEC section
above for what it finished; nothing else of it exists.

## The round of 2026-12-23, evening: done

On `floppy-flipper`; each has its FLIPPER-SPEC section.

- **The finale** (94): the third lock begins the Singularity.
- **Scores and options** (95), every table: the bonus counted out; three best scores with
  initials; balls a game, tilt, "The arrows flip". Camera and Difficulty are gone.
- **The browser page** (96): every table on one page, public.
- **What the tests reach** (97): staged states, a coverage list, a whole game by keys, and the
  game on 86Box's XT, 5150, 286 and 386. An EGA was black and plays now.

- **Every refresh by the machine** (101): the window times the machine, and the box says what will
  happen; the view moves by lines there too. A 4.77 MHz machine stays at half refresh, a 286 does not;
  between them it is by the card. `tests/flipper/ffrate.py` is the bench.
- **The disk** (102): 32 to 37KB off each 360KB disk, launches as quick.
- **"Reload tables"** (85.5) takes a disk changed before the press. The window shows the player's own
  score under the best (95.3), and no table brings a best score of its own.
- **The page** has the three best with initials, the bonus counted and the options (96).

**Red, and known:** `flipper-displays-herc`, `flipper-k640-displays-herc`, `flipper-k640-sound-herc` (a Hercules
at 4.77 MHz: the display's lines wait while the view goes after the ball; held by the owner), and
`flipper-played-herc` in one run of two or three.

**The closing pass** (2026-12-24, on 8e30985ef): every `flipper-*` row, 141 of 146 at the first run; `make
test-full`, 79 of 79 (5 skipped, no C compiler here). Of the five, `flipper-camera-vga` (its emulator did not
start) and `flipper-played-vga` (one late image of 359, 33 pixels, at every refresh on a 4.77 MHz VGA, which
plays at half by itself) passed when run again; the three others are the known red above. The 86Box rows:
Event Horizon's feel passes, 640K's had one late frame of 144 once and none the next time. Not run:
`mega-flipper-*` (no Bochs here).

**In other hands:** ESCAPEMENT, by its own session (110 and up).

**The owner's answers of 2026-12-23:** no video game on the display, no demos and no second
player for the first release; the hole's ring blinks fast and the newest message replaces the
last, as the game has it; rules stay code in each table's file; the game does not ship until
the tables are done and it has videos and a manual.

**Room:** the 360KB disks are at 319 (Event Horizon) and 317 (640K) of 354 clusters; the test
engine is near its 65,024 bytes.

**Still nobody's:** an EGA arm of its own; a real 5150, a real 6845 and a real EGA; anybody
listening to the sound; the extra ball, the mystery award and the moon as a jackpot, which
the brief had.

## Not done

See the round above.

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
- The window: scores are per disk; no scroll bar past 8 tables.
- The camera's rule lets the ball's line leave the view for 8 to 10 frames
  in one staged case (the owner: least important).
- A ball rolling back down the ramp is on the floor's rules up to 12 units
  before it has re-crossed the sill (model; hidden by the cover's trim).
- Not run anywhere: a real 5150, a real EGA, kern_mega since the scores round.

## Planned, not done

- An EGA arm of its own: an EGA plays the CGA's picture.
- ESCAPEMENT, by its own session (FLIPPER-SPEC 110 and up); then tables after it.
- Shipping: videos and a manual first (the owner).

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
   `python3 web/mkpage.py`, `node web/webcheck.js`.
4. An engine round holds: the step trace over 60,000 steps on all three
   cards, `--played` 0 wrong, `--camera` 0 different,
   `ffe1.py` 0 wrong, `ffe7.py` and `ffe8.py` passing, late frames reported.
5. Traps met more than once: a heading in `sim/CHANGES.md` that starts with
   a number or "Part N" fails `tools/checkdocs.py`; test runs leave detached
   emulators (parent pid 1) that must be killed by pid; `docs/INDEX.md`
   must be regenerated after adding a file, and only sees tracked files.
