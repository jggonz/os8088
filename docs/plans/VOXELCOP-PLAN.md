# VoxelCopter — Delivery Plan

[Contract §146](../../SPEC.md#146-voxelcopter--32-bit-voxel-space-helicopter-sim-appsvoxelcop-voxelcopo88)
· [Build diary](../HOW-VOXELCOP-WAS-BUILT.md)
· [Gameplay and review in PR #504](https://github.com/jggonz/os8088/pull/504)

Fly four missions from a single package on `kern_mega`. The renderer uses
386 integer instructions. The game generates terrain and audio at runtime.

## Wave 1 — Foundation & Playable Core
- [x] Dedicated worktree `feat/voxelcopter-386`, `vxc_host.h` ABI, `build32.py` with `fix_486` + `check_386` + `check_no_x87`.
- [x] 16-bit host `voxelcop.asm` with `OS88_PARTS` (`OP_LAZY | OP_SELF | OP_BIG`) embedding `voxel32.bin` inside a single `VOXELCOP.O88`, `SEG_FLAT32` / `SEG_CALL32`, Mode 13h FSX bracket locking, `JOYSTICK.DRV` integration, and `SOUND.DRV` external DMA ring + OPL2/3 music worker.
- [x] Procedural 512×512 terrain + 256×256 mipmap + 4 distinct mission theaters (`Emerald Shield`, `Red Canyon`, `Frost Fjord`, `Volcano Strike`) + atmospheric fog LUT + column-major panoramic sky.
- [x] Fixed-timestep 30 Hz helicopter sim, combat & rescue gameplay (Vulcan, Hydra rockets, Hellfire homing missiles, SAM turrets, radar targets, patrol boats, enemy choppers, flare-marked survivors, friendly helipad repair/rearm/dropoff), keyboard + mouse + analog joystick fusion, and deterministic 120-frame timedemo benchmark.
- [x] Reference C front-to-back slice-major voxel raycaster (3 detail tiers `LOW`/`MED`/`HIGH`), zero-overdraw sky fill, depth-bucketed 3D sprite occlusion, phosphor-green HUD, armored cockpit with heading-up radar MFD, artificial horizon, and live FPS/ms telemetry.
- [x] Procedural 11,025 Hz SB PCM sound effects + procedural OPL2/OPL3 FM synth music.

## Wave 2 — Build Integration & Baseline Performance Measurements
- [x] Wire `Makefile` (`voxelcop`, `voxelcopdisk`, `voxelcophdd`, `voxelcopauto`, `386sx-voxelcop`), update `apps/RETIRED.txt`, `tests/pins.txt`, `tests/toastdyn.txt`, `t_image.py`, `t_diskverify.py`, regenerate `docs/INDEX.md`.
- [x] Boot `voxelcopauto.img` on QEMU 486 and 86Box 386SX-16 without a 387. Boot the 486DX2-66 VLB from a mega system floppy with the game in B. No application faults observed.
- [x] Record 120-frame C and assembly benchmark FPS and per-stage times (`terrain`, `sky`, `sprites`, `hud`, `blit`) for `LOW`, `MED`, `HIGH` across all three machines.

## Wave 3 — i386/486 Optimization Pass
- [x] Hand-tuned `vxc_asm.S` uses `9.23` unsigned-wrap stepping, 3-instruction `SHLD` texel fetch, `h_proj` LUT projection, 4× unrolled column fills (16-bit word writes in 160-wide mode), active-span narrowing & `max_ybuf` slice-skip.
- [x] Hand-tuned zero-overdraw panoramic sky fill (`vxc_sky_fill_320_asm` / `vxc_sky_fill_160_asm`).
- [x] Direct 32-bit `ES = fsi_seg` dirty-rect Mode 13h VRAM blit (`vxc_vga13_blit_rect_asm`) eliminating `HC_PRESENT` mode switch and unnecessary cockpit bus writes.
- [x] Fast 32-bit dword-packed VGA4 Bayer dither (`vxc_dither_vga4_asm`).
- [x] Incremental radar terrain sweep + cached HUD bars/digits (change detection for the center console and attitude ball, fast unrolled `draw_char`).
- [x] Compare the paused C and assembly views in QEMU at each detail level. The top 244 scanout rows matched in all three pairs. See the [timings for all three machines](../HOW-VOXELCOP-WAS-BUILT.md#measured-performance).

## Wave 4 — Tests, Captures & Documentation
- [x] Host unit test `tests/unit/t_voxelcop.py` + `tests/unit/t_voxelcop_host.c`.
- [x] End-to-end guest test `tests/voxelcop.py` (with deliberate failure checks).
- [x] On-the-glass screenshots under `docs/voxelcop/` (windowed VGA4 and VESA8, title, all four missions, 86Box 386SX-16, 86Box 486DX2-66, EGA, CGA and Hercules).
- [x] Finalize `SPEC.md` §146 and `docs/HOW-VOXELCOP-WAS-BUILT.md`.
- [x] Verify mission progression with a host fixture for radar hits, winching, delivery and victory. Exercise retry, pause, mouse control, F2, benchmark cancellation and exit.
- [x] Fit the cockpit on a 200-line desktop and restore the VESA palette on fullscreen exit. Check all three detail levels sample the same sky panorama.

## Wave 5 — Final gates and PR

- [x] Check the generated index and documentation, run `make`, `make budget-check` and build the game, all four game disks and both bootable hard disks.
- [x] Run the `voxelcop-unit`, `voxelcop` and `qemuown` rows. The full suite passed 75 tests and skipped nine requiring MartyPC, the C toolchain or PageDesk.
- [x] Sweep for orphan emulators and test processes.
- [x] Push `feat/voxelcopter-386` and open [PR #504](https://github.com/jggonz/os8088/pull/504) with pinned screenshots, four gameplay clips with sound and paired C and assembly measurements.
