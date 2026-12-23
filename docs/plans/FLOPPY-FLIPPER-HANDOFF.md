# Floppy Flipper - handoff

Where the work stands, for whoever picks it up next: what is on the branch,
what is in the browser build but not yet in the game, what is planned, and
what the owner has still to decide. Kept current as work lands; the plan
(`FLOPPY-FLIPPER-PLAN.md`) is the design record and the diary
(`FLOPPY-FLIPPER-DIARY.md`) how it was built. Last updated 2026-12-23,
with three engine rounds still to report (see "In flight").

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
  `ffcam.py`. The game opens in attract: Enter starts a game. Host side:
  `sim/checks.py`, `sim/trace_check.js`, `sim/web_check.js`.
- **Browser build:** https://claude.ai/artifact/DnVbKFGitZDdUn2jaXs57c
  (the owner made it public; it is republished from `sim/flipper.html`).
- **Reports:** `docs/reports/FLIPPER-OCCLUSION-2026-12-22.md`,
  `docs/reports/FLIPPER-TABLE-FILE-2026-12-22.md`.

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

Figures at the tip: engine part about 52KB of 64KB; table file head 20,652
of 21,504 bytes; VGA pose store 144 of 147 lines; the 360KB disk about 306
of 354 clusters; free memory at the first frame on a 640KB machine about
VGA 147KB, CGA 118KB, **Hercules 41KB**.

## The last rounds' results (nothing of this session is in flight)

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

## Not done

**In the browser build, not in the game:**

- **Help pages** (`sim/HELP.md`, `sim/help.json`: ten pages, 4.4KB). Not
  started in the engine. To decide first: where a page is built on each
  card (VGA's spare video memory is full; the Hercules has 32KB free), an
  opaque 8x8 character routine per card with glyphs copied from
  `OSAPI_FONT_GLYPHS` before the fullscreen bracket, and the H key, which
  is `FFS_SLOW` in the engine today. The attract display's PRESS H page
  is held out by `HELP_UNPORTED` in `tools/fftable.py` until it exists.
  The code belongs outside the engine's segment (FLIPPER-SPEC 41).
  What the attract round learned for it: `ffa_image` returning carry is
  already "no step, no ball, the view not moved", so help is that path
  with attract's clock stopped; a frame with no step idles 60 to 73%, so
  a page can be built over several frames; the chunk cannot be inline
  (the head has about 850 bytes free), so it needs a read of its own; on
  CGA and Hercules a page can be written straight to the glass and
  `FFV_SHOW` restores the view, with no picture memory needed; on VGA
  the video memory is full, so a page is composed in RAM and copied over
  the view; Esc returns `FFX_LEAVE` before anything else and must be
  caught while help is open; page turns can read the key map as
  `ffa_keys` does. The glyph routine is not built or measured.

**Asked for by the owner, not built:**

- **Play scrolling twice as smooth on CGA and Hercules**: the same camera
  speeds shown as two half-steps, one a refresh (a 2-line step shown as
  1 + 1), using the R5 fine scroll. The owner (2026-12-23): "If we can
  afford doing this then yes, we'll do it." What is known (FLIPPER-SPEC
  65, by the round that made fine scroll the default): today every DEAD
  ZONE speed is whole rows, so R5 never changes in play; this needs the
  rows a step gains written before the FIRST of the frame's two rises, a
  new video verb at the middle rise that sets R5 and the start address,
  and the ball's box moved with the half-step. It is a round of its own.
  Price it first on the Hercules, which already misses 12 to 16 frames of
  768. The cheaper alternative, a half-row slowest speed, changes how the
  camera settles and was not chosen.
- **The attract pan's pace** with fine scroll: CGA 13.6 s and Hercules
  12.5 s a pass against VGA's 5.7 s, half as coarse and twice as long. The
  owner has not said which they want; one `shr` in `ffa_cam` restores the
  old pace.

**Faults and debts:**

- On a VGA machine with the desktop set to CGA, opening the package and
  pressing Enter does nothing (the owner, 86Box; a VGA game had been
  played earlier in the session). Not reproduced or looked at.
- **VGA late frames are 12 of 768** at half refresh, up from 4 or 5: two
  are the skill page coming up, about four are the price of a display fix
  (the score's rows never returned after a clip the plunger cut; the
  bounded wait now ages until nothing waits). Hercules 10, CGA 2.
- Hercules `ffe9.py`: 10 images of 1,659 wrong on a quiet machine - 4 to
  6 the known arrival at the other display during a wormhole's clip, 3 or
  4 a display line over a second behind after a mode's end. The second is
  new and its cause was not found.
- On CGA the ball's line was out of the view on 20 of 6,144 images, worst
  28 lines: the camera rule's own gap, not the port's.
- No trace script exercises a saved ball that is then locked; the CGA
  script has no lock.
- FLIPPER-SPEC's sections 58 to 65 are out of numeric order in the file.
- On CGA a lamp on the view's edge rows can show two poses for one
  refresh while the view scrolls (12 of 286 images).
- Nine pairs of neighbouring lamps share a redraw box on CGA and Hercules
  (3X and 4X, 5X and 6X, and others: `LAMP_SHARED` in `sim/props.py`).
  Whether the game shows one in the wrong state is unchecked.
- At launch the table's song starts and cuts to the attract song a bar
  later.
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
owner's words.

## Waiting on the owner

- Two readings of the ball-save rule: the ball served after a lock gets
  its save even if the locked ball was a saved one; a saved ball is still
  offered the skill shot.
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
