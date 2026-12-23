# Floppy Flipper - handoff

Where the work stands, for whoever picks it up next: what is on the branch,
what is in the browser build but not yet in the game, what is planned, and
what the owner has still to decide. Kept current as work lands; the plan
(`FLOPPY-FLIPPER-PLAN.md`) is the design record and the diary
(`FLOPPY-FLIPPER-DIARY.md`) how it was built. Last updated 2026-12-23.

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
  palette, clips, words), `ffe8.py` (palette cycles), `ffcam.py`. Host side:
  `sim/checks.py`, `sim/trace_check.js`, `sim/web_check.js`.
- **Browser build:** https://claude.ai/artifact/DnVbKFGitZDdUn2jaXs57c
  (the owner made it public; it is republished from `sim/flipper.html`).
- **Reports:** `docs/reports/FLIPPER-OCCLUSION-2026-12-22.md`,
  `docs/reports/FLIPPER-TABLE-FILE-2026-12-22.md`.

## What the game on this branch does

Event Horizon plays on VGA, CGA (192 lines) and Hercules from one package:
physics ported step for step from the model, the DEAD ZONE camera, props on
the wheel, both glass displays with words and clips, music by state, pause,
palette cycles on a clock. The desktop window (table list, table picture,
options, Play, About) is in as a prototype the owner called "right
direction".

**The engine is BEHIND the model on this branch, on purpose.** The table
track's last four rounds are merged, and the engine has not ported them.
`tools/fftable.py` carries two stopgaps so the game still builds and plays
as it did (`PLUNGER_LEGACY`, `PLUNGER_UNPORTED`, and three of the plunger's
nine poses). Until the port:

- `tests/flipper/ffe2.py`'s step trace will NOT match (the model's plunger,
  ball save and skill rule differ from the engine's).
- The game launches by the old continuous plunger.

## In the browser build, not yet in the game

Each has its specification in the table track; `sim/CHANGES.md` has the
exact constants and logic.

1. **The plunger: sixteen exact launches** (four notches of four places;
   `PL_SUB`, `PL_V[16]` per rate), nine poses, the ball riding the cap
   (`ball_dy`), the snap back on release. Remove `fftable.py`'s stopgaps
   with it.
2. **Ball save once per real ball** (state word `saved`).
3. **The first top lane after a launch settles the skill shot.**
4. **A ball that can go nowhere is thrown back** (end of `move()`).
5. **The skill-shot page** on the lower display (`sim/DISPLAY-SKILL.md`),
   and a touched plunger cutting the launch clip short
   (`sim/CLIPS-RULE.md` 4b).
6. **HORIZON targets on CGA and Hercules** now have a fallen pose, and the
   PLATE shows them fallen: the engine must draw `on` for every standing
   target at a serve.
7. **Locked balls drawn beside the black hole.**
8. **Attract mode** (`sim/ATTRACT.md`, `sim/attract.json`): the pan, the
   lamp show as data, the display's pages, the keys that start a game.
9. **Help pages** (`sim/HELP.md`, `sim/help.json`): ten pages in 4.4KB.
   Open: where a VGA help screen lives (the spare video memory is full;
   a claim while help is open looks cheapest). H is `FFS_SLOW` in the
   engine today and must move.
10. **Occlusion** - the ball under the ramp's rails. The cover layer is
    made (`art/eh-cover-{vga,cga,herc}.png`, `art/eh-cover.json`,
    `sim/ffcover.py`). A VGA prototype sits in the engine behind `FF_OCC`
    (off). To build on all three cards, then an optimisation pass, as the
    owner asked.
11. **The ramp's arrow moved** and the art around it; plates and strips
    are rebuilt and reach the game through the table file by themselves.

## Engine work in flight or queued

- **Landed 2026-12-23** (plan 6.2.13): the three display faults, with
  `tests/flipper/ffe9.py` holding the glass to a model of the canvas; the
  table file's VGA art in pixel order and one copy of the clips (237KB,
  was 284KB). Its price: Hercules late frames 12 to 16 of 768 where they
  were 7 or 8.
- **Queued, in this order:** port items 1 to 7 above; occlusion (10) and
  its optimisation pass; attract and help (8, 9).
- **A fault to reproduce:** on a VGA machine with the desktop set to CGA,
  opening the package and pressing Enter does nothing (86Box; a VGA game
  had been played earlier in the session). A refusal must say why.
- **In flight when this was last updated**: the ramp's arrow being centred
  on the ramp (table track).
- **The window's debts:** opening takes 9.0 s against 7.0 for the old
  window; a launch is 1.3 to 1.8 s slower (a claim crosses a 64KB page and
  its read is split); coming back from a game takes 2.3 to 3.4 s; the
  spine reads the engine's score through two offsets taken off the
  engine's map (`build/fflink.inc`) where two words in the engine's header
  are the proper way; EGA not looked at; best scores are per disk; no
  scroll bar past 8 tables.
- **Known and left:** late frames at half refresh of 768 - VGA 4 or 5, CGA
  4 or 5, Hercules 12 to 16 (up from 8 with the displays' late pass); on
  the Hercules one arrival at the other display during a wormhole's clip
  is wrong for a few images; the camera's rule lets the ball's line leave the view for
  8 to 10 frames in one staged case (the owner: least important); at every
  refresh a few wrong images on VGA and Hercules; the display's
  status-page turn is counted in frames, not time.
- **Not run anywhere yet:** kern_mega, EGA, a real 5150.

## Planned, not started

- Table rules as a compiled script (they are `ffrules.inc` by hand today).
- The EGA arm (86Box only).
- kern_mega arms and verification.
- The other four tables. Another session has painted four designs for a
  retro computer table: `FLOPPY-FLIPPER-RETRO.md`.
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
   cards (once the port is in), `--played` 0 wrong, `--camera` 0 different,
   `ffe1.py` 0 wrong, `ffe7.py` and `ffe8.py` passing, late frames reported.
5. Traps met more than once: a heading in `sim/CHANGES.md` that starts with
   a number or "Part N" fails `tools/checkdocs.py`; test runs leave detached
   emulators (parent pid 1) that must be killed by pid; `docs/INDEX.md`
   must be regenerated after adding a file, and only sees tracked files.
