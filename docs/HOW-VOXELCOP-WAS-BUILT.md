# How VoxelCopter Was Built

[Contract §146](../SPEC.md#146-voxelcopter--32-bit-voxel-space-helicopter-sim-appsvoxelcop-voxelcopo88)
· [Delivery plan](plans/VOXELCOP-PLAN.md)

Fly four combat and rescue missions over islands, canyons, snowfields and
volcanic ridges. Destroy the radar stations, winch the pilots aboard and
bring them home. The game generates the scenery, aircraft and music. The
package needs `kern_mega`, a 386SX or later CPU and 2 MB of contiguous
extended memory plus 128 KB of headroom. It adds no kernel code.

[Watch all four missions with sound in PR #504](https://github.com/jggonz/os8088/pull/504)
· [Controls and objectives](../apps/voxelcop/README.TXT)

## First flight

```sh
make mega voxelcop voxelcopdisk voxelcophdd voxelcopauto
qemu-system-i386 -cpu 486 -m 16 -vga std -boot c \
  -drive file=build/voxelcopauto.img,if=ide,format=raw,snapshot=on \
  -device sb16,iobase=0x220,irq=7,dma=1 -device adlib
```

Press **Alt+Enter** on VGA, **1** through **4** for a briefing and **Enter**
to take off. Raise the collective with **Q**, fly forward with **W** and
steer with **A** and **D**. Use **Space** for the cannon, **Tab** for rockets
and **M** for a missile when the lock lights up. Slow down over a flare and
lower the collective with **E** to winch a survivor aboard.

## Architecture

- **Single self-contained package (`VOXELCOP.O88`, 116,480 B packed).**
  `apps/voxelcop/voxelcop.asm` (6,130 B image, 1,575 B BSS) embeds the flat
  32-bit engine `build/voxel32.bin` (111,056 B image, 1,272,816 B BSS) as
  Part 0 using `OS88_PARTS` (`OP_ASSET`, `OP_LAZY | OP_SELF | OP_BIG`). No
  sidecar `.BIN` or data archive is needed.
- **Pure-386 integer toolchain (`apps/voxelcop/build32.py`).**
  Compiles with `clang -target i386-none-elf -m32 -march=i386 -mno-80387
  -mno-sse -mno-mmx -O2`, rewrites `bswapl` on general registers, rejects the stack pointer,
  assembles with `-march=i386`, and enforces `check_386` and `check_no_x87` on
  every object file (no exception list).
- **16↔32-bit ABI (`apps/voxelcop/vxc_host.h`).**
  Uses `SEG_FLAT32` (2–4 MB contiguous extended RAM arena) and `SEG_CALL32`
  synchronous hostcalls at `0x00000900` (`HC_LOG`, `HC_GET_TICKS_MS`,
  `HC_YIELD`, `HC_POLL_INPUT`, `HC_PRESENT`, `HC_GET_INFO`, `HC_SET_TITLE`,
  `HC_EXIT`, `HC_SND_OPEN`, `HC_SND_CLOSE`, `HC_AUDIO_POLL`, `HC_SND_KICK`,
  `HC_SET_PAL`). `HC_AUDIO_POLL` with `a1=1` performs a lightweight pure clock
  read without `OSAPI_KEY_MAP` or `vc_mpump`.
- **Procedural theaters (`apps/voxelcop/vxc_world.c`).**
  Generates 512×512 terrain height+color cells, a 256×256 distance mipmap, a
  16-band fog LUT, and a 256×148 column-major panoramic sky with seamless
  clouds and radial sun halo for *Emerald Shield*, *Red Canyon*,
  *Frost Fjord*, and *Volcano Strike*.
- **Simulation, controls, and audio (`vxc_sim.c`, `vxc_audio.c`).**
  Fixed 30 Hz flight physics with hover assist, Vulcan cannon, Hydra rockets,
  Hellfire homing missiles, SAM turrets, rotating radars, patrol boats, enemy
  choppers, flare-marked survivor winch rescues, and helipad RTB. Fuses
  keyboard, fullscreen relative mouse, and calibrated analog joystick input
  via `JOYSTICK.DRV`. Mixes 12 procedural 11,025 Hz PCM effects into
  `SOUND.DRV`'s external DMA ring alongside a 4-channel procedural OPL2/OPL3 FM
  score.
- **Display paths (`vxc_render.c`, `vxc_asm.S`).**
  Windowed 320×200 supports `VESA8` (DAC `16..255`), `VGA4` (4×4 Bayer ordered
  dither), and `MONO1` (4×4 Bayer luminance). `Alt+Enter` / `Game > Full
  Screen` enters Mode 13h (`OSAPI_FSX_RUN`, `FSXM_VGA13`) with three runtime
  detail tiers (Low uses 160 columns and 56 slices, Medium uses 160 and 76, High uses 320 and 88) and `F8`
  live toggling between C reference and pure-386 assembly. On a short desktop,
  the window uses four 34-line bands. The 84-line flight view leaves room for
  the entire 52-line panel. Briefings use all 136 lines. On leaving fullscreen
  the host stages the current image and desktop palette before the window
  manager repaints. This avoids showing the 6-bit VGA palette in VESA8.

## Optimization Diary

1. **Grid-cached procedural world generation (`vxc_world.c`).**
   The initial generator ran ~9.4M `hash2d()` calls and ~2M 32-bit divisions
   per mission (~13.4 s on QEMU 486), which also contaminated early benchmark
   timings when `F9` called `vxc_sim_start_mission(0)` before resetting the
   benchmark timer. Precomputing octave grids (`4×4`..`64×64` for fbm,
   `4×4`..`32×32` for ridged, `8×8`..`32×32` for clouds), a 256-byte smoothstep
   LUT, inverse dome radii, and row-pointer shading cut boot+load+world-gen to
   **4.5 s total** on QEMU.
2. **Accurate per-stage profiler & lightweight clock reads (`voxelcop.asm`, `vxc_main.c`).**
   Adding `a1=1` clock-only mode to `HC_AUDIO_POLL`, anchoring `bench_reset()`
   *after* world generation and any pending `HC_SET_PAL` vsync, and passing
   `clock_fn = NULL` outside benchmarks/perf-overlay brought stage sums within
   **0.5–0.8%** of `total_ms / 120` and dropped measured `sim` from 14,313 µs
   to **216–327 µs/frame**.
3. **Register-kept pure-386 slice raycaster (`apps/voxelcop/vxc_asm.S`).**
   `SLICE_FUNC_CLEAN` keeps `u` (`%esi`), `v` (`%edi`), `ybuf_ptr` (`%ebx`),
   `map` (`%ebp`), and `hproj` (`%edx`) live across the loop with zero spills on
   occluded columns, uses native 386 `shldl` for zero-mask 9.23 texel wrapping,
   computes `y * 320` via `lea`/`shll`, writes 16-bit word pairs in 160-wide
   mode, and unrolls vertical span fills 4×.
4. **Renderer & cockpit hot paths (`vxc_render.c`, `vxc_libc.c`, `vxc_audio.c`).**
   Precomputed `proj_inv_z` and `yclip_bucket` (eliminating 176 divides/frame),
   added front-to-back active-span narrowing `[x_lo..x_hi]`, halved mid-frame
   audio poll cadence to every 32 slices, upgraded `vxc_memset`/`vxc_memcpy`/
   `seg_put` to `rep stosl`/`rep movsl`, replaced `pos %= end` with a subtract
   loop in `vxc_audio.c`, added zero-mul sky column stepping, unrolled
   in-bounds `draw_char`, switched radar sweep to zero-mul stepping (8 rows/
   frame), and added change detection for both the center console and the
   right attitude ball.
5. **Direct Mode 13h dirty-rect VRAM blit (`vxc_vga13_blit_rect_asm`).**
   Writes straight to `ES = fsi_seg` using `rep movsl` (avoiding the
   `HC_PRESENT` 32→16→32 switch) and skips static cockpit bezels and borders,
   only blitting the center console and right MFD when their dirty flags fire.
6. **Cache the starting position and entities for the current theater.**
   The title flyover already built the world. Starting a flight or trying
   again can reuse it. Restore the original entities and random generator,
   reset ammunition and effects, and keep the flattened rescue sites. On one
   QEMU 486 run the time from pressing Enter to the title disappearing went
   from 115 to 4 BIOS ticks. Selecting Red Canyon again went from 114 to 2
   ticks. Switching theaters still builds a new map.
7. **Keep the benchmark separate from the mission.** F9 saves the flight
   before the scripted flyover. Both completion and Escape restore the
   aircraft, camera, targets, weapons and pause state. When changing maps
   the renderer rebuilds the world outside the timed interval.
8. **Keep one sun in the sky.** A 320-pixel pass had wrapped the 256-column
   panorama inside a single frame, occasionally showing two suns. All tiers
   now sample 160 columns with two pixels per column. High still clips each
   pixel against the terrain. A host test compares the two sky widths at a
   yaw that crosses the panorama boundary in each theater.

## Measured performance

Each row is a 120-frame Mode 13h flyover with F3 telemetry on. F1 selects
detail, F8 switches renderer and F9 starts the run. The stage columns show
per-frame time for terrain, sky, objects, HUD and blit. The total also
includes input, simulation and sound. QEMU timing varies with host load.

### 86Box Am386SX-16, OTI-067 ISA VGA, no 387

| Detail | Renderer | FPS | Terrain ms | Sky ms | Objects ms | HUD ms | Blit ms |
|---|---|---:|---:|---:|---:|---:|---:|
| Low | C | 2.2 | 251 | 15 | 14 | 74 | 46 |
| Low | ASM | 2.9 | 165 | 10 | 14 | 60 | 46 |
| Medium | C | 1.9 | 338 | 15 | 14 | 57 | 46 |
| Medium | ASM | 2.6 | 223 | 9 | 14 | 48 | 46 |
| High | C | 1.1 | 661 | 20 | 14 | 91 | 46 |
| High | ASM | 1.5 | 435 | 14 | 14 | 71 | 46 |

### 86Box 486DX2-66, Cirrus GD5428 VLB

| Detail | Renderer | FPS | Terrain ms | Sky ms | Objects ms | HUD ms | Blit ms |
|---|---|---:|---:|---:|---:|---:|---:|
| Low | C | 56.3 | 9 | 1 | 1 | 1 | 3 |
| Low | ASM | 70.6 | 6 | 0 | 1 | 1 | 3 |
| Medium | C | 50.5 | 11 | 1 | 1 | 1 | 3 |
| Medium | ASM | 63.8 | 8 | 0 | 1 | 1 | 3 |
| High | C | 32.3 | 22 | 1 | 1 | 1 | 3 |
| High | ASM | 43.0 | 15 | 0 | 1 | 1 | 3 |

### QEMU 486, standard VGA, SB16 and AdLib

| Detail | Renderer | FPS | Total ms | Terrain µs | Sky µs | Objects µs | HUD µs | Blit µs |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Low | C | 30.6 | 3921 | 26416 | 363 | 1827 | 2716 | 139 |
| Low | ASM | 79.1 | 1516 | 5901 | 367 | 1877 | 2704 | 177 |
| Medium | C | 24.9 | 4812 | 34481 | 234 | 1737 | 2373 | 134 |
| Medium | ASM | 84.2 | 1425 | 6424 | 328 | 1612 | 2314 | 134 |
| High | C | 12.6 | 9485 | 72529 | 171 | 1976 | 2877 | 149 |
| High | ASM | 64.4 | 1863 | 9635 | 439 | 1684 | 2450 | 185 |

The 386SX runs the game, but even Low reaches only 2.9 FPS in this test.
The DX2-66 reaches 43.0 FPS on High. In 86Box the only exceptions logged
were the kernel's two string-restart probes at boot. The 386SX booted
`voxelcopauto.img`. The 486 used a private `mega.img` with an autostart
link to the package on drive B.

## Gameplay checks

- **QEMU 486.** Chose Red Canyon from the Game menu, paused and resumed,
  entered fullscreen, changed heading and collective with the mouse, hid
  and restored the cockpit, cancelled F9, and quit to the desktop. On a
  paused frame the top 244 scanout rows matched pixel for pixel between C
  and assembly at all three detail levels. The comparison excludes the
  changing status message and instruments.
- **Display changes.** Three consecutive VESA8 → Mode 13h → VESA8 cycles
  returned to the same mission with the correct colors. On 86Box, EGA,
  Hercules and CGA kept the window open and reported “No Mode 13h display”
  on Alt+Enter. A 3 MB QEMU machine reported “Need 2MB extended RAM”.
- **Simulation.** A host fixture places projectiles at radars and positions
  the helicopter over each survivor and the base. It checks winching,
  delivery, victory and advancement through all four missions, including the
  return to Emerald Shield. The recordings show live flight and combat.
- **Audio.** The guest test checks the FM and PCM tracks separately. Omitting
  the corresponding device deliberately fails each check. The four videos
  use the combined guest audio as the clock for the captured frames.
- **Limits.** These runs used emulators. Joystick mapping was checked with
  simulated input. Physical controllers and a full campaign flown by hand
  remain untested.

## Screenshots

| Emerald Shield | Red Canyon |
|---|---|
| ![Emerald Shield](voxelcop/qemu-fsx-m1-emerald.png) | ![Red Canyon](voxelcop/qemu-fsx-m2-canyon.png) |
| **Frost Fjord** | **Volcano Strike** |
| ![Frost Fjord](voxelcop/qemu-fsx-m3-frost.png) | ![Volcano Strike](voxelcop/qemu-fsx-m4-volcano.png) |

All four flights above were captured in QEMU 486 with VGA Mode 13h on High.

| QEMU title | QEMU benchmark cancellation |
|---|---|
| ![Title](voxelcop/qemu-fsx-title.png) | ![Paused flight restored](voxelcop/qemu-cancel.png) |
| **QEMU VGA4** | **QEMU VESA8 after fullscreen** |
| ![VGA4](voxelcop/qemu-windowed-vga4.png) | ![VESA8](voxelcop/qemu-vesa8.png) |
| **86Box 386SX, ISA VGA** | **86Box 486DX2, VLB VGA** |
| ![386SX](voxelcop/86box-386sx-fsx.png) | ![486DX2](voxelcop/86box-486vlb-fsx.png) |
| **86Box EGA** | **86Box Hercules** |
| ![EGA](voxelcop/86box-ega.png) | ![Hercules](voxelcop/86box-hercules.png) |
| **86Box CGA** | **86Box CGA after Alt+Enter** |
| ![CGA](voxelcop/86box-cga.png) | ![CGA refuses Mode 13h](voxelcop/86box-cga-refusal.png) |
