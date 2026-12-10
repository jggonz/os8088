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

## Sound Blaster and AdLib (2026-12-08)

The owner asked for full Sound Blaster support. They chose **sampled effects,
mixed with the voices**, with FM instruments for an AdLib alone, and **no
music**. The plan is [ROBOTCHESS-SB-PLAN.md](plans/ROBOTCHESS-SB-PLAN.md)
and the contract is SPEC.md §142.6 and §143.4.

- **The speaker's freeze was the thing to remove.** A voice through
  `os88pcm_play` holds the scheduler for the clip, so the desktop and the
  battle stop for 0.3 to 1.0 s each time a robot talks. On a Sound Blaster
  nothing needs to stop: the DSP fetches its own samples by DMA.
- **One stream, summed.** A card has one PCM stream (§34.3), and a battle
  wants the attack line (frame 0) and the attack effect (frame 6) at once.
  `apps/os88sbmix.inc` keeps one 8 KB external ring in the package's own DMA
  claim and **adds** each new clip into what is still queued, `rate/16`
  samples ahead of where verb 9 says the card is. Writing the total to the
  ring's control word, then calling verb 1, both extends a playing stream and
  resumes a halted one, in the driver's own `cli` window.
- **Blocks, padding and a guard.** The driver halts at a block whose bytes
  are not all fed. Every total is therefore a whole 256-byte block padded with
  silence, and one more block of silence follows it. The few samples the card
  reads past a halt are quiet, not stale.
- **The UI task does the card's work.** Verb 0 and the FM verbs are
  UI-callback-only, and the battle runs on the worker. A cue is a bit set
  with one `or` (no task switch can split it) and a `W_ONWAKE`; the
  speaker's tones still play directly from the worker, as before. The worker
  also asks `sbmix_idle` each frame. After 2 s of quiet it wakes the window
  to close the stream, so RobotChess does not hold the card between moves.
- **Effects made, not borrowed.** `tools/roboches_sfx.py` synthesizes all
  thirteen from oscillators, a 16-bit LFSR, one-pole filters and envelopes:
  a falling square-wave zap for the Sentry Bot, a rising whine and a thrust
  for the Strider, gated crackle over a 70 Hz hum for the Arc Priest, a noise
  blast with a falling sine boom for the Fortress, a charge-then-vibrato
  beam for the Sovereign, two slams and an inharmonic ring for the Overlord,
  then a chirp, a whirr, a footfall, a clank, a blast with falling debris,
  a two-tone alarm and a power-down. The first render ranged from RMS 12 to
  81 at the same peak (a square-wave alarm against a transient clank). The
  generator now levels by loudness: loud effects are scaled down, and quiet
  ones are driven into a tanh limiter that holds the 0.70 peak, so every
  effect sits at RMS 25 of 127 under the voices.
- **The disk.** The bank packs 27,110 to 21,245 bytes, because noise barely
  compresses. That took RobotChess from 55 clusters to 78 when `games360.img`
  had 11 free. The owner chose full-length effects over shortened ones or
  rendering them on the 8088. RobotChess moved to `games2-360.img` under that
  disk's own rule, and left `megaapps120.img`, which was exactly full.
- **What the XT runs found.** `tests/robochessound.py` drives a 2-Player
  game on MartyPC's 4.77 MHz XT and reads the game's state through its map.
  It found three faults, none visible in the source alone.
  1. **A driver bug.** The second clip's verb 1 came back with 7. A
     breakpoint on the driver's refusal showed `[sbl_total]` at 0D03h after
     an open with 0D00h: the block-shift code had borrowed CL, and CX was
     the total. The Video Player never noticed, because its first block
     interrupt re-reads the total from memory. SOUND.DRV now keeps CX (2
     bytes, SPEC.md §34.5.3), and the mixer ignores that one refusal for
     older drivers.
  2. **Verb 0 wants the full half.** A 0.09 s chirp opened as 512 bytes, and
     verb 0 asks for 2,048 whatever the block. The refusal sent the game back
     to the speaker for good. An opening total is now padded to 2,048.
  3. **The FM instruments clicked.** Every patch had release rate 15, so a
     note was its attack and then gone. The AdLib capture held 0.2 s across
     a whole game. The release rates now set each effect's length, and the
     capture holds 2.7 s.
- **Measured.** A key pressed during a 630 ms voice line moved the cursor in
  817 ms. The idle board takes 800 to 817 ms on that harness. The Battle
  Stage drew 21 to 23 frames while its sound played, against none while the
  speaker's clip held the desktop. One `sbmix_play` costs 4.9 to 17.8 ms on
  the UI task. In `ringmove-roboches` the ring moved 8b40 to 9060 under a
  compaction and played from there. That took two compactions: the first
  moves the region up, and only the second finds the hole above the ring.

## Speed on a 4.77 MHz 8088 (2026-12-08)

The first release was slow on an XT. On MartyPC a walk frame took about 3 s
and a Battle Stage frame about 5.4 s, so a capture's 24 frames took over two
minutes. The goal for this pass was smooth animation with the same pixels.
Every change was checked by capturing frames and comparing them with the
original renderer.

**How it was measured.** `docs/roboches/qa/rcperf.py` drives a scripted game
on MartyPC. It captures the board at the end of every redraw (a breakpoint on
the redraw's unlock) and times frames by the guest clock. It can also sample
where the CPU spends its time, by label. `docs/roboches/qa/rcbuild.sh` builds
any revision with `-DRC_FREEZE_IDLE`, which stops the idle bob so that two
builds draw the same frames. Three findings shaped the method:

- **The original was not deterministic across bands.** It rejected a robot
  against a box narrower than the robot. A crown or foot that crossed a band
  edge was dropped, depending on where the bands fell. Both builds now use the
  whole box, and the reference build gets the same one-line fix.
- **Scanout captures tear.** `fbuf` returns the card's last scanout, so rows
  below the beam still showed the previous frame. Identical runs differed, and
  this looked like a renderer bug for a while. Captures now read video memory:
  plane 0 on VGA and EGA, and the banked framebuffer on Hercules and CGA.
- **With clean captures, real bugs stood out.** A steep line computed its
  column limit after `rcv_addr` had overwritten the X register, so lines near
  the right edge stopped early. A battle's first frame left the selection's
  target markers that a full repaint would have wiped. A fighter's stroke
  could land one pixel past the stage's byte columns on Hercules.

**What made it fast**, in the order it was built:

1. An exact span rasteriser. Lines step a byte pointer and mask instead of
   plotting pixels, and jump to the band in closed form. Spans fill whole
   bytes. This alone roughly halved the frame times.
2. Deadline pacing. The worker sleeps to a 110 ms deadline instead of a fixed
   sleep after the frame.
3. A scene cache in one movable heap claim (35 KB on VGA): the scene, the bare
   board and the stage background. A walk frame copies the scene and draws
   only the walker and the robots in front of it. A battle frame copies the
   stage background and draws only the fighters.
4. Dirty rects. A move's end, a battle's start and a selection change compose
   only the squares, markers and robots they changed. Merging neighbouring
   rects (`rc_rects_merge`) cut the move-end pause by a third, because
   neighbouring rects had been drawing the same robots twice.
5. Taller bands. Each band redraws every primitive that touches it. Raising
   the band from 64 to 128 rows cut battle frames by 13%. At 216 rows,
   VGA's 211-row stage fits in one band, which cut them another 11%. The band
   is now 17 KB of BSS, up from 5 KB.

Mean times on MartyPC's 4.77 MHz XT. In each cell, the left figure is the
original renderer and the right is this one. Every captured frame matches the
original exactly on all four adapters.

| Adapter | Walk frame | Battle frame | Move end | Battle start | Battle end |
|---|---|---|---|---|---|
| VGA, long game (369 frames) | 2.96 → 0.105 s | 5.35 → 0.245 s | 6.30 → 1.15 s | 7.58 → 1.91 s | 6.05 → 1.17 s |
| EGA, short game (51 frames) | 2.98 → 0.120 s | 5.64 → 0.235 s | 6.66 → 0.99 s | 7.69 → 1.35 s | 6.53 → 0.80 s |
| Hercules, short game | 3.00 → 0.122 s | 5.62 → 0.265 s | 6.61 → 1.01 s | 7.67 → 1.41 s | 6.50 → 0.85 s |
| CGA, short game | 2.32 → 0.123 s | 3.75 → 0.210 s | 4.08 → 0.75 s | 4.93 → 1.20 s | 4.01 → 0.71 s |

Walk frames now run at the 110 ms tick. Battle frames run at four to five per
second. Starting and ending a capture still takes about a second, because a
move's end redraws every robot near the squares it changed from vectors.
The next step would be a sprite cache of board robots. Off the battle stage,
a robot's image depends only on its piece, its colour, its row and its x
phase, so each could be rasterised once and blitted with a mask afterwards.

