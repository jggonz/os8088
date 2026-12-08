# How RobotChess Was Built

*An animated black-and-white vector BattleChess game for os8088 across VGA,
EGA, CGA and Hercules — windowed and full screen, with inverted monochrome
support.*

## Starting point and design goals

os8088 had wireframe demos (`WIRE`), arcade remakes, board games (`BYTEOPOLY`),
and isometric duels (`isoTron`), but no chess game — and certainly no
BattleChess-style animated robot showdown. The goal for **RobotChess**
(`apps/roboches/`, `ROBOCHES.O88`, SPEC.md §142) was to combine:

1. **Crisp black-and-white vector art** inspired by classic arcade vector
   monitors and Interplay's *Battle Chess*, rendered entirely by 8086 integer
   rasterization into a 1bpp horizontal band buffer (`OSAPI_GFX_BLIT1`).
2. **Six distinct animated robot classes**, each with a recognizable chess
   silhouette on the 3D-projected board and a signature multi-phase capture
   attack inside a zoomed-in Vector Battle Stage.
3. **True multi-adapter & dual-mode support:** windowed and full screen
   (`OSAPI_FULLSCREEN`) across VGA (640×480), EGA (640×350), Hercules
   (720×348) and CGA (640×200), adapting board proportions to each display's
   pixel aspect ratio.
4. **Real monochrome inversion:** toggling `Invert Monochrome` (`I`) flips the
   actual 1bpp band bits before blitting and swaps HUD `CBLACK`/`CWHITE`,
   delivering genuine white-on-black glowing vector graphics on 1bpp Hercules
   and CGA screens (where `OSAPI_GFX_BLIT1_PEN` is ignored by the kernel) as
   well as VGA and EGA.

## Architecture log

- **Package layout:** pure 8086 assembly (`cpu 8086 -w+error`), modularized
  across `roboches.asm`, `rcboard.inc`, `rcai.inc`, `rcvec.inc`,
  `rcrobots.inc`, and `rcdraw.inc`. Zero kernel changes, zero new API slots.
- **Heap hygiene:** declares `OS88_REGION_MOVABLE` and
  `OS88_WORKER_RESTARTABLE` with an explicit `OS88_STACK_256` worker stack
  verified against `t_stkclass.py` and `t_stkapps.py`.
- **Single-write rendering:** horizontal 64-row bands (80 bytes/row = 5,120
  bytes BSS) rasterize filled polygons, hatched squares, wireframe edges, and
  weapon effects offscreen, optionally invert in one wordwise pass, and commit
  in a single `OSAPI_GFX_BLIT1` per band. HUD text uses opaque `OSAPI_FONT_RUN`
  exclusively (`t_textrules.py` clean).

## Milestones and measurements

- **Binary & memory footprint:** `ROBOCHES.O88` assembles cleanly under
  `cpu 8086 -w+error` at ~16 KB raw image (~12.6 KB compressed with `lz4+E8`),
  9,262 bytes BSS (including the 5,120-byte 640×64 offscreen band buffer),
  **0 bytes** added to `kern_big`, `kern_small`, or `kern_mega`.
- **Four floppy geometries verified:** `make robochesdisk` builds and verifies
  1.44 MB, 720 KB, 1.2 MB and 360 KB FAT12 disks.
- **MartyPC 4.77 MHz 8088 captures (`docs/roboches/shots/`):**
  - VGA (640×480×16): windowed desktop view, `1. e2-e4` gameplay/move log, and
    inverted vector polarity (`I`).
  - Hercules (720×348 1bpp): windowed normal, windowed inverted monochrome, and
    full screen (`OSAPI_FULLSCREEN`) inverted monochrome.
  - CGA (640×200 1bpp): aspect-corrected (`gfxe_aspect`) windowed normal and
    full screen inverted monochrome.
- **Key bugs caught live on MartyPC:**
  1. `W_PAINT` delivers the window pointer in `SI`, not `BX`; loading `[rc_win]`
     into `BX` fixed `OSAPI_WM_DISPLAY` and `OSAPI_TASK_SPAWN`.
  2. `rcv_hline` had `mov ah, 7` clobbering `AX = b1` and `mov cx, bx`
     clobbering `CH = left_mask`, causing a 64 KB `rep stosb` wraparound.
  3. `rc_sq_x` and `rc_sq_center` stored half-width in `DX` across `mul cx`
     (which zeros `DX`), shifting squares right by `+hw`.
  4. `rcv_circle` and `rcv_burst` used `mov cl, 6` while holding `x2` in `CX`,
     and `rcv_bolt` held `ny` in `DX` across `imul`; saving them on the stack
     fixed circle/burst/bolt geometry and restored XT render speed.
  5. Added dirty-band updates (`rc_redraw_two_sq`, `rc_worker_redraw_walk`) and
     `rcr_ext_ink` so Black robots' crowns, wings, coils, and weapons stay
     razor-sharp in both normal and inverted polarities.

## The control panel (2026-12-07)

The owner asked for the right-hand column to look like hardware, with "black
and white raised buttons", from a mockup: a turn plate, a robot portrait, LCD
boxes, a move log and push buttons. The board was left alone at the owner's
instruction.

- **One band, one blit.** Every face, 2 px drop shadow, bezel and dither is
  drawn into the board's own 1bpp band buffer (`rc_draw_hud`) and committed
  with `OSAPI_GFX_BLIT1`. Invert mode therefore flips the panel with the
  board for free. Text goes down afterwards in opaque `OSAPI_FONT_RUN`.
- **A portrait for free.** The portrait reuses `rc_draw_robot` at a scale fitted
  to whatever height remains (`rc_hud_layout`). It shows the side to move's
  Overlord, or the attacker in its attack pose during a capture.
- **Buttons that do something.** The six buttons mirror the keys (U N B F I S).
  The four toggles are drawn pressed in while on. `rc_hit_button` runs before
  the board hit test.
- **The cost.** The package grew from 12.6 KB to 13.7 KB packed, with 9 words of
  layout BSS. Capture frames repaint only the stage title, not the panel.

## The disks

A machine at main `dff76b0dc` already had the 1.44 MB and 1.2 MB apps disks
within a few clusters of full. RobotChess was taken off those two and
`small360.img` (SPEC.md §142.4, a dated §24.6.1 decision), and stays on
`games360.img`, the 720 KB apps disk, `small720.img` and its own
`make robochesdisk` floppies. It needs no multi-disk installer even with its
voices (53.6 KB).

## The voices (2026-12-07)

The owner asked for a **reusable** text-to-speech module, with each robot
given a personality, built on eSpeak and saved into the package.

- **Render on the host, ship the result.** No synthesizer could speak at
  conversational speed on a 4.77 MHz 8088. `tools/os88speak.py render`
  drives eSpeak NG (meSpeak's engine, maintained) from a TOML voice script.
  It trims, low-passes and resamples to 5 kHz with a windowed sinc, then adds
  each voice's character: a comb echo, a ring modulator, tanh drive for the
  speaker, and an optional level crush. The WAVs and `RENDER.json` (version,
  command line, effects, SHA-256 of each clip) are committed like generated
  artwork, so `make` never needs eSpeak.
- **Six personalities**, each a different eSpeak NG robot variant, pitch and
  effect chain:

  | Robot | Personality | Voice |
  |---|---|---|
  | Sentry Bot | the eager rookie | `robosoft3`, quick |
  | Strider Mech | the hotshot | `UniRobot`, fast |
  | Arc Priest | the eerie prophet | `croak` with a 70 Hz ring hum |
  | Fortress Mech | the stoic tank | `robosoft5`, deep |
  | Sovereign Mech | the regal commander | `anikaRobot` |
  | Overlord Mech | the menacing ruler | `robosoft` at pitch 8 with a 32 Hz buzz |
- **The bank.** `os88speak.py pack` writes a 'SPK1' bank (a directory of
  offset/length words and then 8-bit samples) and a NASM include of clip
  numbers and per-line rows. The bank holds 14 clips, 8.8 s and 44,301 bytes.
  It rides in `ROBOCHES.O88` as a lazy LZ4 part, 38,402 bytes packed.
- **Playing.** `apps/os88speak.inc` is about 70 bytes over `os88pcm_play`. That
  player may only run on the UI task, so lines decided on the worker (a
  battle starting, check, mate) are parked in `rc_say_req` and spoken from
  `W_ONWAKE`.
- **Memory.** The bank is fetched only when `SND_CAP_PCM_EXCL` is offered, so
  kern_small never claims it. The claim is declared movable through the parts
  standard's `OP_ONMOVE` hook.
- **Heard on the emulated XT.** A MartyPC run recorded the speaker
  (`MARTYPC_WAV`). It shows one burst per line where expected: about 0.65 s for
  each of three pawn pick-ups ("Sentry ready!") and 0.35 s for the capture's
  "Zap!".

## Measured on a 4.77 MHz 8088 (MartyPC)

The board's animations are slow on an XT, and that predates the panel: the PR's
original binary measures the same. A walk frame takes about 2.6 s (one move is
about 21 s), and a Battle Stage frame about 5.6 s (a capture's 24 frames take
about 2¼ minutes). Space or a click skips a battle, and `B` turns battles off.
Speeding up the board is an open item.
