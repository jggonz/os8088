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
