# RobotChess — delivery plan

Animated black-and-white vector art BattleChess for os8088.

RobotChess (`apps/roboches/`, `ROBOCHES.O88`) brings Battle Chess-style
animated robot duels to the 4.77 MHz IBM PC/XT and every os8088 display
adapter — VGA, EGA, CGA and Hercules — in both windowed and full screen modes,
with a dedicated inverted colour option for monochrome screens. The binding
contract is SPEC.md §142. No game state or API slot belongs in the kernel.

## Delivery stories

Each wave builds cleanly under `cpu 8086 -w+error` and is verified before the
next wave begins. The build diary is
[HOW-ROBOTCHESS-WAS-BUILT.md](../HOW-ROBOTCHESS-WAS-BUILT.md).

- [x] **Foundation:** isolated worktree (`feat/robotchess`), SPEC.md §142
  contract, delivery plan and diary scaffold.
- [x] **Chess Engine & AI:** full FIDE legal move generator (check, pin,
  castling, en passant, promotion, checkmate/stalemate/draw, undo) and
  iterative alpha-beta AI (Scout / Tactician / Overlord + 2P + AI-vs-AI Demo)
  in pure 8086 assembly (`rcboard.inc`, `rcai.inc`).
- [x] **Vector Engine & Robot Battle Art:** 1bpp band rasterizer (`rcvec.inc`)
  with fast clipped lines, filled polygons, hatching, starbursts, lightning
  bolts, bit-level monochrome inversion, and 6 distinct articulated vector
  robot models + 6 distinct multi-phase capture attack animations
  (`rcrobots.inc`).
- [x] **3D Board, Windowed & Full Screen Shell:** 3D perspective chessboard,
  aspect-aware layout across VGA/EGA/Hercules/CGA, zoomed Vector Battle Stage,
  tactical HUD, `OSAPI_FULLSCREEN` + `Alt+Enter`/`F` toggle, mouse & keyboard
  play, `Invert Monochrome` (`I`) with `os88data.inc` persistence, sound cues,
  and movable/restartable worker (`rcdraw.inc`, `roboches.asm`).
- [x] **Build, Packaging & Disks:** Makefile targets (`roboches`,
  `robochesdisk` across 360 KB / 720 KB / 1.2 MB / 1.44 MB), regenerated
  `docs/INDEX.md`, and clean asm/movable/text/stack/mega static gate checks.
- [x] **Hardware control panel:** raised black-and-white push buttons (UNDO,
  NEW, ANIM, FULL, INV, SND), turn plate, robot portrait, LCD readouts and a
  sunken move log, one band and one blit (SPEC.md §142.1.1). Verified on
  MartyPC VGA (`docs/roboches/qa/rcqa.py`).
- [x] **Disks:** off the full 1.44 MB/1.2 MB apps disks and `small360.img`, on
  `games360.img`, the 720 KB apps disk, `small720.img` and its own floppies
  (SPEC.md §142.4). `make` green.
- [x] **Robot voices:** reusable `tools/os88speak.py` + `apps/os88speak.inc`
  (SPEC.md §143), six eSpeak NG personalities, a 44 KB lazy bank part
  (SPEC.md §142.5). The emulated speaker capture shows each line.
- [x] **XT animation speed:** walk frames went from about 3 s to 0.105 s and
  battle frames from 5.4 s to 0.245 s on VGA on MartyPC's 4.77 MHz 8088.
  Every captured frame matches the original renderer on VGA (369 frames), EGA,
  Hercules and CGA (51 each). See SPEC.md §142.1.2 and the diary's speed
  section. Open: the move-end and battle-start pauses of about 1 to 2 s, which
  a board-robot sprite cache could shorten.
- [x] **Remaining Verification:** `docs/roboches/qa/rcqa.py` passes on MartyPC
  for VGA, EGA (a `VIDEO=ega` tree), Hercules and CGA. It plays a capture
  through the whole Battle Stage and clicks `INV` and `F`/`Esc`. The shots,
  including 2× Battle Stage filmstrips, are in `docs/roboches/shots/`. `make`
  is green, and `make test-full` ran once at the end (result in the PR).

## Architectural decisions

1. **Pure 8086 assembly, zero kernel footprint.** Building as a standalone
   native `.O88` requires no SmallerC compiler, runs fast on a 4.77 MHz 8088,
   and runs the exact same binary on `kern_big`, `kern_small` and `kern_mega`.
2. **One 1bpp band buffer (5,120 bytes) + `OSAPI_GFX_BLIT1`.** Every vector
   primitive writes into an offscreen 640×64 horizontal band in BSS and commits
   once per band — zero flicker, single pixel write, and true 1bpp bit
   inversion on Hercules/CGA monochrome displays where `OSAPI_GFX_BLIT1_PEN`
   is ignored.
3. **`OSAPI_FULLSCREEN` (§11.2) for full screen.** Gives crisp native
   full-resolution vectors (640×480 VGA, 640×350 EGA, 720×348 Hercules,
   640×200 CGA) with mouse cursor, keyboard events and clean `Esc`/`F`/
   `Alt+Enter` return on every adapter.
4. **Zoomed Vector Battle Stage on captures.** Preserves board readability at
   normal piece scale while delivering unmistakable, multi-phase animated robot
   attack moves (Laser Cutter Zap, Siege Cannon Salvo, Rocket Lance Charge,
   Tesla Lightning Strike, Orbital Beam & Blade, Seismic Hammer Smash) at
   heroic vector scale even on 200-line CGA.
