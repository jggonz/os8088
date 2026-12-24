# Floppy Flipper probes P1 and P3: the unchained 320x200 table, and what a palette step costs

**A measurement, taken 2026-12-22** on branch `floppy-flipper` at `119c3f71d`
plus the probe itself, on MartyPC (the commit pinned in
`tools/martypc/UPSTREAM`), machine `os8088_xt_vga`: an XT, 8088 at 4.77 MHz,
with a VGA. The probe is `tests/ffprobe/ffp1.asm`, driven by
`python3 tests/ffprobe/ffp1.py`. It serves
`docs/plans/completed/FLOPPY-FLIPPER-PLAN.md` section 18.

**Read every figure as a floor for the card.** MartyPC's VGA charges no ISA
wait states and its own documentation calls this machine a correctness
instrument, not a timing one. The instructions are timed exactly; the card is
not. No real VGA has run this.

## What was asked

- **P1.** Does an unchained 320x200 in 256 colours hold a 320x600 table and
  scroll it by the CRTC start address alone?
- **P3.** What does rewriting palette entries cost, and how many fit in
  vertical blanking?

## What was done

- The mode is the Video Player's: `FSXM_MODEX`, then mode 13h's 400-line
  vertical timing written back (`vp_scrset`, table `vp_vt200m`).
- Event Horizon's concept art (`docs/plans/floppy-flipper/art/eh-vga.png`,
  192,000 bytes) was read off a floppy 16 lines at a time and dealt to the
  four planes. Its 256-entry palette was loaded whole.
- The loop waits for vertical sync to begin, steps six colour cycles (56
  colours; the star twinkle's 8 only on alternate steps) every third frame,
  moves a camera and writes the start address, then lets one refresh pass.
- The host counted CPU clocks between labels with breakpoints.

## What was found

| | measured |
|---|---|
| the mode | 320x200, shown as 640x400 by the emulator; the table scrolls over all 400 lines of travel |
| frame period at half refresh | 136,200 clk, so a refresh is 68,100 (70.08 Hz) |
| loading the table from a 360KB floppy | 17.7 s of guest time, uncompressed, in 16-line reads |
| a palette step, **unrolled** `lodsb / out` | 6,691-6,706 clk for 56 colours; 5,785 for 48 |
| a palette step, **looped** | 9,725-9,735 clk for 56 colours; 8,398-8,421 for 48 |
| a frame with no palette step | 82 clk between the same two labels |
| camera and start-address write | 500 clk |

Derived from those:

- **Unrolled, a colour costs about 114 clk** ((6,700 - 5,786) / 8), or 38 a
  byte. **Looped, about 165**, or 55 a byte. The plan had estimated about 100
  a colour and the reuse inventory 65-75 unrolled; the measurement is higher
  than both.
- **Six cycles add about 300 clk of set-up** between them (6,700 less 56 x
  114).
- **What fits in blanking:** from the start of vertical sync to the first
  displayed line is about 37 scan lines in this mode, roughly 5,600 clk
  [derived from the mode's timing, not measured here]. That is about **49
  colours unrolled, or 34 looped**. All 56 at once (6,700 clk) do not fit.
- A frame is two refreshes, so it has two such windows: about 98 colours a
  frame if the palette wheel uses both.

## What it means for the plan

- **P1 is answered yes** on this emulator: the mode needs no new mode-set
  code, no wrap, no panning and no split.
- **The palette budget is about 49 colours a blanking window, not 70.** The
  palette wheel must stagger its cycles across the two windows of a frame,
  and the unrolled writer is not optional.
- Whether writing the DAC outside blanking sparkles is a property of real
  cards and cannot be seen here.
- **Loading needs the parts loader's compression and larger reads:** 17.7
  seconds for one card's art is what the plain way costs.

## Not answered here

- Real-card timing, sparkle, and when a real card latches the start address.
- 86Box, which the plan also names for P1.
- Any cost of drawing: this probe writes no pixel after the upload.
