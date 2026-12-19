# VoxelCopter — Delivery Plan

[Contract §146](../../SPEC.md#146-voxelcopter--32-bit-voxel-space-helicopter-sim-appsvoxelcop)
· [Build diary](../HOW-VOXELCOP-WAS-BUILT.md)

A 100% original, asset-self-contained 32-bit protected-mode Comanche-style
Voxel Space combat & rescue helicopter simulator for `kern_mega` on
386SX/386DX/486+ (pure 386 integer ISA, zero x87 FPU, zero 486+ opcodes, zero
external WADs/GRPs).

## Wave 1: Foundation & Playable Core
- [x] Dedicated worktree `feat/voxelcopter-386`, `vxc_host.h` ABI, `build32.py` with `fix_486` + `check_386` + `check_no_x87`.
- [x] 16-bit host `voxelcop.asm` with `OS88_PARTS` (`OP_LAZY | OP_SELF | OP_BIG`) embedding `voxel32.bin` inside a single `VOXELCOP.O88`, `SEG_FLAT32` / `SEG_CALL32`, Mode 13h FSX bracket locking, `JOYSTICK.DRV` integration, and `SOUND.DRV` external DMA ring + OPL2/3 music worker.
- [x] Procedural 512×512 terrain + 256×256 mipmap + 4 distinct mission theaters (`Emerald Shield`, `Red Canyon`, `Frost Fjord`, `Volcano Strike`) + atmospheric fog LUT + column-major panoramic sky.
- [x] Fixed-timestep 30 Hz helicopter sim, combat & rescue gameplay (Vulcan, Hydra rockets, Hellfire homing missiles, SAM turrets, radar targets, patrol boats, enemy choppers, flare-marked survivors, friendly helipad repair/rearm/dropoff), keyboard + mouse + analog joystick fusion, and deterministic 120-frame timedemo benchmark.
- [x] Reference C front-to-back slice-major voxel raycaster (3 detail tiers `LOW`/`MED`/`HIGH`), zero-overdraw sky fill, depth-bucketed 3D sprite occlusion, phosphor-green HUD, armored cockpit with heading-up radar MFD, artificial horizon, and live FPS/ms telemetry.
- [x] Procedural 11,025 Hz SB PCM sound effects + procedural OPL2/OPL3 FM synth music.

## Wave 2: Build Integration & Baseline Performance Measurements
- [x] Wire `Makefile` (`voxelcop`, `voxelcopdisk`, `voxelcophdd`, `voxelcopauto`, `386sx-voxelcop`), update `apps/RETIRED.txt`, `tests/pins.txt`, `tests/toastdyn.txt`, `t_image.py`, `t_diskverify.py`, regenerate `docs/INDEX.md`.
- [x] Boot `voxelcopauto.img` on QEMU 486, 86Box 386SX-16 (no 387), and 86Box 486DX2-66 VLB with zero CPU faults.
- [ ] Record 120-frame timedemo baseline FPS and per-stage ms (`terrain`, `sky`, `sprites`, `hud`, `blit`) for `LOW`, `MED`, `HIGH` across all three machines.

## Wave 3: i386/486 Optimization Pass
- [x] Hand-tuned pure-386 `vxc_asm.S`: `9.23` unsigned-wrap stepping, 3-instruction `SHLD` texel fetch, `h_proj` LUT projection, 4× unrolled column fills (16-bit word writes in 160-wide mode), active-span narrowing & `max_ybuf` slice-skip.
- [x] Hand-tuned zero-overdraw panoramic sky fill (`vxc_sky_fill_320_asm` / `vxc_sky_fill_160_asm`).
- [x] Direct 32-bit `ES = fsi_seg` dirty-rect Mode 13h VRAM blit (`vxc_vga13_blit_rect_asm`) eliminating `HC_PRESENT` mode switch and unnecessary cockpit bus writes.
- [x] Fast 32-bit dword-packed VGA4 Bayer dither (`vxc_dither_vga4_asm`).
- [x] Incremental radar terrain sweep + cached HUD bars/digits (lossless center-console & attitude-ball dirty hashes, fast unrolled `draw_char`).
- [ ] Verify pixel equivalence (C vs ASM) and re-measure all 3 machines across `LOW`/`MED`/`HIGH`.

## Wave 4: Tests, Captures & Documentation
- [x] Host unit test `tests/unit/t_voxelcop.py` + `tests/unit/t_voxelcop_host.c`.
- [x] End-to-end guest test `tests/voxelcop.py` (with deliberate failure checks).
- [x] On-the-glass screenshots under `docs/voxelcop/` (windowed VGA4, title, all 4 missions, 86Box 386SX-16, 86Box 486DX2-66).
- [x] Finalize `SPEC.md` §146 and `docs/HOW-VOXELCOP-WAS-BUILT.md`.

## Wave 5: Final Gates & PR
- [ ] `os88index.py --check`, `checkdocs.py`, `make`, `make budget-check`, `make mega voxelcop voxelcopdisk voxelcophdd voxelcopauto`, `t_voxelcop.py`, `os88test.py soak -k voxelcop`, `make test-full`.
- [ ] Orphan process sweep.
- [ ] Push `feat/voxelcopter-386` and open PR with pinned screenshots and Before → After benchmarks.
