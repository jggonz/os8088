# VESA bank switches on kern_mega, before and after the direct register

**This is a measurement and it is not maintained.** Taken on 2026-12-05 on
branch `vc/bank`, on top of `893382259`. It is the second half of
`VESA-MEGA-BANK-2026-12-05.md`: that report measured what a reflected `4F05h`
costs; this one measures what SPEC.md 120.20 (a Cirrus's own GR09, in
protected mode only) buys. **Every time here is an 86Box time**, not a cycle
count: 86Box is not cycle-accurate, and the ratios between rows on one machine
are what is claimed.

## The answer

A window switch THROUGH THE DRIVER (two one-row fills, the second a window or
more away, so each makes one switch; the same two fills in one window is the
control: `ACROSS - SAME`, halved), `CL-GD5428` ISA, VBE 1.2, 1024x768x16,
kern_mega:

| machine | before (reflected `4F05h`) | after (GR09 written directly) | |
|---|---|---|---|
| Micronics 386DX-25 (`vm/386-mega-cdrom`) | **188.1 us** a switch | **7.1 us** | 26.6x |
| MR BIOS 286-16 (`vm/at286-port`) | **470.1 us** a switch | **14.8 us** | 31.8x |

The raw rows (us an iteration; each iteration is two fills):

| row | 386 before | 386 after | 286 before | 286 after |
|---|---|---|---|---|
| `SAME 2x fill 8x1` (no switch) | 85.23 | 85.23 | 174.63 | 174.63 |
| `ACROSS 2x fill 8x1` (two switches) | 461.50 | 99.35 | 1114.91 | 204.24 |
| `4F05h BH=1 get` (the BIOS round trip, untouched) | 187.08 | 187.08 | 467.53 | 467.53 |
| `FILL 624x1` | 399.52 | 395.91 | 531.35 | 522.23 |

"Before" is the shipped `build/vesa.drv` (what kern_mega ran before this
change); "after" is `build/megak/vesa.drv`. The `4F05h` row is the BIOS call
the direct path no longer makes, and its figure agrees with the first report's
187.1 / 467.6 us. The per-switch before figures agree with it too (188 and 470
us: one reflection plus the register write).

What it means for the operations that report listed, as a straight multiply
(switches counted there, times above; **estimates, not runs**):

| operation, 1024x768x16 | switches | 386 before | 386 after | 286 before | 286 after |
|---|---|---|---|---|---|
| a held title-bar drag, per second | ~950 | 178 ms/s (18%) | 6.7 ms/s (0.7%) | 444 ms/s (44%) | 14 ms/s (1.4%) |
| a drag's release (624x440 moved) | ~2,400 | 449 ms | 17 ms | 1.12 s | 36 ms |
| a menu dropped and closed | 130 | 24 ms | 0.9 ms | 61 ms | 1.9 ms |
| the arrow across a window edge, per packet | 6 | 1.1 ms | 43 us | 2.8 ms | 89 us |

## What was built

SPEC.md 120.20; `drivers/vesa/vesa.asm` (`vx_ident` at the attach, in the
attach-only region; `vx_bkchk` and `vx_bkreg`, and `vx_setwin`'s third arm);
`tests/megabank.py` and its two soak rows; two rows in VESABENCH. The chipset
shipped is the Cirrus Logic GD542x/543x and no other.

**It is gated to kern_mega's driver arm** (`-DPKG_MEGA`, `$(MEGADIR)/vesa.drv`,
substituted into every kern_mega system disk by `$(MEGADRIVERS)`). The first
build put the code in the shipped `VESA.DRV` and `make` failed at once:
`build/setup-360.img` needs 707 clusters and holds 706, because the packed
driver grew 4,065 -> 4,309 bytes and that crossed a 1KB cluster on a disk with
none to spare. The owner's rule for kern_mega-only code that costs disk
(SPEC.md 20.18) is the answer, and the shipped `VESA.DRV` is byte-for-byte what
it was (4,065 packed, image 7,996). On kern_mega the shipped driver still
works, by the reflected `4F05h`.

| image | bytes | packed | loader claim |
|---|---|---|---|
| `build/vesa.drv` (shipped, every kernel) | 7,996 | 4,065 | 16 x 512, unchanged |
| `build/megak/vesa.drv` (kern_mega arm) | 8,180 | 4,321 | 16 x 512 (8,192): 12 bytes left |
| the same, `VXNOBANK=1` | 8,180 | 4,225 | the knob drops `vx_ident` only |

`MEGA_RESIDENT` 61,952, unchanged; kern_big 95,232 and kern_small 56,832 of
their budgets, unchanged (`make budget-check`): no kernel byte moved.

## The proof the register is the BIOS's, and the picture

`vx_bkchk` (protected mode, at `VXV_PM`'s arming and after every `VX_SETMODE`)
reads GR0B for the unit, derives the shift, has the BIOS set a window and
compares GR09 with the formula; a mismatch keeps `4F05h`. On the Cirrus the
BIOS reports 16KB granularity at 1024x768x16 (`vx_wsh` 2, GR09 = window) and
4KB at 800x600x8 (`vx_wsh` 4, again GR09 = window), so both unit settings are
exercised by the two modes.

`tests/megabank.py` boots 86Box twice (the arm, and the same arm built
`-DVXNOBANK`), reads `vx_chip`/`vx_dispi` out of the driver's data above 1MB
(arm: 1 and 2; knob: 0 and 0), opens B:, drags the Disk window from the top to
the bottom of the screen, and compares the two screenshots below the menu bar's
clock. **0 differing pixels in all six comparisons**, 1024x768x16 and 800x600x8,
desktop / window open / window dragged (a 286 arm boot against the 386's too:
0). Red arms, recorded in the row: the shift's `sub` made an `add` ->
`vx_dispi` 0, "the arm is NOT DIRECT"; and with the compare also removed ->
`vx_dispi` 2 and 39,344 / 39,284 wrong pixels.

## What is NOT here

- **Tseng ET4000, Trident 8900/9000, S3, ATI 28800:** not shipped. No machine
  here can prove any of them (the ISA/VLB cards 86Box offers on the profiles that
  boot are the Cirrus), and an unverified chipset keeps `4F05h`. Each is one more
  arm in `vx_ident` and one register in `vx_setwin`.
- **A real Cirrus:** never run. 86Box's `cl_gd5428_isa` implements GR09/GR0B
  and CR27 as the databook says, and its BIOS's `4F05h` writes GR09; a real
  card is the same chip family, which is what the self-check is for.
- **The `kern_big` real-mode path** is unchanged by design (SPEC.md 120.8). Its
  attach does not run the probe either (the shipped image has no `vx_ident`).
- **No `SYSTEM.CFG` switch:** the off switch is the build knob `VXNOBANK=1`.
