# VESA bank switches on kern_mega: what a reflected 4F05h costs

**This is a measurement and it is not maintained.** It was taken on 2026-12-05 on branch `vc/mega`, on top of
`4d4601d0f`. It is the number VIDEO-COMPLETE-PLAN M6 asked for (refusals
R16/R17). The question was whether kern_mega should build a linear-framebuffer
path, because a VESA card that is not Bochs/QEMU's `dispi` switches banks
by a REFLECTED `int 10h AX=4F05h` (SPEC.md 120.3.4, 120.17). **86Box is not
cycle-accurate, so every time here is an 86Box time.** The ratios
between rows on the same machine are what this report settles.

## The answer

| machine (86Box, `cl_gd5428_isa`, VBE 1.2) | `4F05h` kern_big (real mode) | `4F05h` kern_mega (reflected) | reflection's own cost |
|---|---|---|---|
| Micronics 386DX-25 (`vm/386-mega-cdrom`) | **28.4 us** | **187.1 us** | +158.7 us (6.6x) |
| MR BIOS 286-16 (`vm/at286-port`) | **55.1 us** | **467.6 us** | +412.6 us (8.5x) - a CPU reset each way |

The 286 figure agrees with the ~412 us the Victory 286 measured for a
reflection on real hardware (KERN-MEGA-PLAN 5). That is the first
agreement between 86Box and the iron on this path.

**On its own, the per-switch cost is not the problem. What drives it is how
often the desktop switches.** At 1024x768x16 one 64KB window is 32 rows, so
any drawing that walks down the screen and then back up switches banks
repeatedly. Counted with a counting build of VESA.DRV
(`inc word` in `vx_setwin`'s switch path, never committed). The counts come
from QEMU on kern_big and the times from 86Box. The count is a property of the
geometry and of the driver's code, which is the same on kern_mega:

| operation, 1024x768x16 | switches | kern_big 386 | kern_mega 386 | kern_mega 286 |
|---|---|---|---|---|
| full-screen fill (arithmetic: 1.5MB / 64KB) | 24 | 0.7 ms | 4.5 ms | 11.2 ms |
| the arrow moving inside one window | 0 | - | - | - |
| the arrow moving with its 12-row cell ON a window edge, per packet | 6 | 0.17 ms | 1.1 ms | 2.8 ms |
| a title-bar drag HELD (still or moving), per second | **~950** | 27 ms/s (2.7%) | **178 ms/s (18%)** | **444 ms/s (44%)** |
| a drag's release: a 624x440 window moved and repainted | ~2,400 | 68 ms | **449 ms** | **1.12 s** |
| a menu dropped and closed | 130 | 3.7 ms | 24 ms | 61 ms |
| a window's close box (the desktop repainted under it) | 90 | 2.6 ms | 17 ms | 42 ms |

At 800x600x8 (7.3 windows a screen) the same held drag is ~510 switches a
second and its release ~740 switches.

The fill rows of VESABENCH were the same within a tick on both kernels.
`FILL 624x200` makes 7 switches, so on the 286 they add 2.9 ms to 96 ms. That
is why the bench's own `4F05h/FILL share` row reads 0-1 permille: a
fill is the WRONG operation to judge banking by. A fill walks the screen once.
The window manager's outline and repaint walk it many times.

## Recommendation: neither BUILD the LFB nor DROP the problem - a direct bank register per chipset

- **The linear framebuffer would not reach the machines where the cost is
  large.** Both measured machines carry an ISA Cirrus whose BIOS is VBE 1.2.
  VBE 1.2 has no `PhysBasePtr` and offers no linear framebuffer. A 286 cannot address
  an aperture above 16MB anyway (SPEC.md 120's real limit). An LFB needs a VBE 2.0
  BIOS on a VLB/PCI card in a 486 or a Pentium. On those machines the
  reflection is a CR0 round trip on a faster CPU, below the 386's 187 us.
  M6 does not support building it now. It stays a candidate for a later
  pass on a VBE 2.0 card, with its own measurement.
- **A direct bank register removes the reflection everywhere it hurts,
  the 286 included.** The Cirrus GD542x/543x family switches with one
  `out` to graphics-controller register 9 (offset 0, in 4KB or 16KB units).
  That is the same register the card's own 4F05h writes. Tseng ET4000 uses
  port 3CDh, and Trident, S3 and the ATI 28800 each have one or two port
  writes as well. VESA.DRV would identify the chip at attach in real mode,
  from the VBE OEM string plus the chip's ID register. In protected mode it would
  bank through that register, as `vx_setwin`'s `dispi` arm already does for
  Bochs/QEMU, and keep 4F05h for an unknown chip. The cost is a few
  microseconds a switch instead of 159 or 413, taken in VESA.DRV's own
  bytes and not in the resident kernel. It also removes the int 10h from the mouse ISR.
  Real mode keeps 4F05h: there the BIOS call is 28-55 us, and §120.8's
  decision stands.
- **And separately: a held drag should not switch 950 times a second.**
  The window manager's drag redraws its frame continuously even when the
  pointer is still, and its edges are drawn one after another down the
  screen. On kern_big that is 2.7% of a 386 and harmless. On kern_mega it is
  the largest term in the table. It belongs to the window manager's owner
  and was not investigated here.

## How it was taken

- 86Box at `tools/86box/UPSTREAM`'s pin with this tree's patches
  (`python3 tools/os88box.py build`). Each profile was launched with
  `--set Video.gfxcard=cl_gd5428_isa --turbo`, and both have a seeded CMOS.
  A: was `make vesabench`'s `vesabench.img` (kern_big), or its kern_mega twin
  (`os88qmpmega.mega_twin`: `build/mega.img` with the fixture's SYSTEM.CFG
  and AUTOSTRT link). B: was a copy of `vxbench.img`. The machine ran 120-180 emulated
  seconds held, then `quit`, and `VESABNCH.TXT` was read back off the B:
  copy with mtools. All four runs chose 1024x768x16 on that card.
- `vm/486-vesa` (the 2026-10-22 baseline's machine) does not get past its
  BIOS in this container: "CMOS system options not set / CMOS display type
  mismatch", and F1 enters AMI setup, which cannot be driven here
  (MEGA-RELEASE-PLAN 7 T1). The 386 figure is the upper bound for it.
- The counts came from QEMU (`-vga std`, kern_big, `tools/mouse.py --screen
  1024x768`), reading the counter through QMP before and after each
  operation, with the bench's own window as the dragged window.

The raw reports are four `VESABNCH.TXT` files, kept with the run's logs and
not in the tree:

| row | 386 big | 386 mega | 286 big | 286 mega |
|---|---|---|---|---|
| `4F05h BH=1 get` | 28.38 | 187.05 | 55.05 | 467.63 |
| `FILL 624x200` (tick-timed) | 82,389 | 82,389 | 96,120 | 96,120 |
| `FILL 624x1` | 391.8 | 399.5 | 516.4 | 531.4 |
| `FILL 8x8` | 151.2 | 155.9 | 296.7 | 303.5 |
| `BLITD 624x16 x2` | 11,126 | 11,131 | 14,042 | 14,049 |
| `FONT_RUN 78 cells` | 14,017 | 14,020 | 28,555 | 28,558 |

(us an iteration, 86Box's clocks.)
