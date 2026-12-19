# How VoxelCopter Was Built

[Contract §146](../SPEC.md#146-voxelcopter--32-bit-voxel-space-helicopter-sim-appsvoxelcop)
· [Delivery plan](plans/VOXELCOP-PLAN.md)

VoxelCopter (`apps/voxelcop/`, `VOXELCOP.O88`) is a 100% original,
asset-self-contained Comanche-style Voxel Space combat and rescue helicopter
simulator built as a flagship 32-bit protected-mode application for `kern_mega`
on 386SX, 386DX, and 486+ machines. It requires no external commercial WADs or
GRPs, no x87 FPU, and no 486+ opcodes (§41.1), and adds **0 resident bytes** to
every kernel.

## Architecture

- **Single self-contained package (`VOXELCOP.O88`, 115,680 B packed).**
  `apps/voxelcop/voxelcop.asm` (6,086 B image, 1,575 B BSS) embeds the flat
  32-bit engine `build/voxel32.bin` (110,304 B image, 1,273,584 B BSS) as
  Part 0 using `OS88_PARTS` (`OP_ASSET`, `OP_LAZY | OP_SELF | OP_BIG`). No
  sidecar `.BIN` or data archive is needed.
- **Pure-386 integer toolchain (`apps/voxelcop/build32.py`).**
  Compiles with `clang -target i386-none-elf -m32 -march=i386 -mno-80387
  -mno-sse -mno-mmx -O2`, rewrites any emitted `bswapl` via `fix_486`,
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
  clouds and radial sun halo for four missions: *Emerald Shield*, *Red Canyon*,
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
  detail tiers (`LOW`: 160w/56s, `MED`: 160w/76s, `HIGH`: 320w/88s) and `F8`
  live toggling between C reference and pure-386 assembly.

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
   frame), and added lossless dirty hashes for both the center console and the
   right attitude ball.
5. **Direct Mode 13h dirty-rect VRAM blit (`vxc_vga13_blit_rect_asm`).**
   Writes straight to `ES = fsi_seg` using `rep movsl` (avoiding the
   `HC_PRESENT` 32→16→32 switch) and skips static cockpit bezels and borders,
   only blitting the center console and right MFD when their dirty flags fire.

## Measured Performance (Before → After)

All measurements use the deterministic 120-frame flyover benchmark (`F9` / `B`).
No VoxelCopter CPU faults occurred on any target (only `kern_mega`'s documented
boot-time `mega_strcal.i1`/`.i2` string-restart probes in 86Box stderr).

### QEMU 486 (`-cpu 486 -m 16`, std VGA, SB16 + AdLib)

| Tier | Mode | FPS | Total (ms / 120f) | Terrain (µs) | Sky (µs) | Sprites (µs) | HUD (µs) | Blit (µs) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| **HIGH** (320w, 88s) | C baseline (`show_perf=1`) | 16.3 | 7,359 | 53,236 | 96 | 1,851 | 4,451 | 244 |
| **HIGH** (320w, 88s) | ASM pass 1 (`show_perf=1`) | 34.4 | 3,480 | 17,261 | 869 | 2,982 | 6,070 | 221 |
| **HIGH** (320w, 88s) | ASM final (`show_perf=1`) | **48.5** | **2,472** | **12,290** | 939 | 2,074 | 3,444 | 188 |
| **HIGH** (320w, 88s) | ASM final (`show_perf=0`, soak) | **62.3–67.0** | **1,789–1,924** | **9,398–10,137** | 505–592 | 1,675–2,100 | 1,753–1,893 | 124–138 |
| **MED** (160w, 76s) | C baseline (`show_perf=1`) | 29.9 | 4,012 | 25,639 | 245 | 1,652 | 4,332 | 197 |
| **MED** (160w, 76s) | ASM final (`show_perf=1`) | **75.3** | **1,592** | **6,893** | 283 | 1,825 | 2,840 | 159 |
| **LOW** (160w, 56s) | C baseline (`show_perf=1`) | 37.1 | 3,226 | 19,223 | 248 | 1,614 | 4,277 | 241 |
| **LOW** (160w, 56s) | ASM final (`show_perf=1`) | **77.2** | **1,553** | **6,186** | 272 | 1,946 | 2,918 | 168 |

### 86Box Am386SX-16 (`386sx-doom`, no 387, OTI-067 ISA VGA, SB16)

| Tier | Mode | Bench FPS | Terrain (ms) | Sky (ms) | Sprites (ms) | HUD (ms) | Blit (ms) |
|---|---|---:|---:|---:|---:|---:|---:|
| **HIGH** (320w, 88s) | C baseline | 1.0 | 720 | 20 | 14 | 97 | 57 |
| **HIGH** (320w, 88s) | ASM final | **1.5** | **436** | 14 | 14 | **71** | **46** |
| **LOW** (160w, 56s) | ASM final (live view) | **3.3–3.5** | **156–163** | 7–9 | 8–16 | **52–72** | **45** |

*Note:* On the 16 MHz Am386SX with a 16-bit ISA `OTI-067` VGA card, `B = 45 ms`
is near the physical ISA bus transfer floor for the active 320×148 viewport plus
MFDs (~53 KB).

### 86Box 486DX2-66 VLB (`486-vlb`, Cirrus GD5428 VLB, SB16)

| Tier | Mode | Bench FPS | Terrain (ms) | Sky (ms) | Sprites (ms) | HUD (ms) | Blit (ms) |
|---|---|---:|---:|---:|---:|---:|---:|
| **HIGH** (320w, 88s) | ASM final | **43.5** | **15** | 0 | 1 | 1 | 3 |
| **LOW** (160w, 56s) | ASM final | **72.0** | **6** | 0 | 1 | 1 | 3 |

## Screenshots

### Windowed VGA4 (QEMU 486, `vxc_dither_vga4_asm`)
![Windowed VGA4](voxelcop/qemu-windowed-vga4.png)

### Fullscreen Mode 13h Title (QEMU 486)
![FSX Title](voxelcop/qemu-fsx-title.png)

### Mission 1: Emerald Shield (QEMU 486, HIGH 320w)
![Emerald Shield](voxelcop/qemu-fsx-m1-emerald.png)

### Mission 2: Red Canyon (QEMU 486, HIGH 320w)
![Red Canyon](voxelcop/qemu-fsx-m2-canyon.png)

### Mission 3: Frost Fjord (QEMU 486, HIGH 320w)
![Frost Fjord](voxelcop/qemu-fsx-m3-frost.png)

### Mission 4: Volcano Strike (QEMU 486, HIGH 320w)
![Volcano Strike](voxelcop/qemu-fsx-m4-volcano.png)

### 86Box Am386SX-16 (`386sx-doom`, OTI-067 ISA VGA, no 387)
![86Box 386SX-16](voxelcop/86box-386sx-fsx.png)

### 86Box 486DX2-66 VLB (`486-vlb`, Cirrus GD5428 VLB)
![86Box 486DX2-66](voxelcop/86box-486vlb-fsx.png)
