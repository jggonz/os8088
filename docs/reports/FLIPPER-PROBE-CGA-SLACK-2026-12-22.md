# Floppy Flipper: the CGA camera beyond the ring's slack, with all 200 lines kept

**A measurement, taken 2026-12-22** on branch `floppy-flipper` at `d3dc8ae2f`
plus the probe's change, on MartyPC (the commit pinned in
`tools/martypc/UPSTREAM`), machine `os8088_5150_cga_gla`: a 5150, 8088 at
4.77 MHz, with a CGA, which MartyPC times cycle by cycle. The probe is
`tests/ffprobe/ffp2.asm`; the check is `python3 tests/ffprobe/ffp2.py fast`.

It follows `FLIPPER-PROBE-P2-P5-P8-2026-12-22.md`, which found that the CGA
ring's slack holds two entering rows and so caps the camera at two rows per
start-address change. That report suggested showing 192 lines instead of 200
to buy more slack. The owner asked for a better answer than cutting the view.

## The idea

The slack is the only part of the ring that is not on the glass **while a
frame is being shown**. Once the frame's display is over, none of it is. A
third and a fourth entering row land on rows that are about to leave the
view, so they can be written **after vertical sync begins**, over rows the
finished frame no longer needs. The start address taken at the next frame
shows them in their new place.

- Scrolling down, those rows are the new frame's last, so nothing presses.
- Scrolling up, they are the new frame's first: they must be written between
  the sync's start and the first displayed line, 38 scan lines, about 11,500
  clocks on this card.

## What was measured

| | measured |
|---|---|
| camera at 8 lines (4 rows) a frame, fine scroll on | two rows before the sync, two after |
| the two rows written after the sync | 7,898-7,918 clk |
| 120 consecutive refreshes, down the table's full travel and back up, each finished frame compared line by line with the picture itself | **0 wrong lines in the worst frame** |
| the most the view moved between two refreshes | 8 lines |

The check is against the source picture, not against the frame before, so a
row that was never written, or was shown before it was written, would show as
a line matching nothing.

## What it means

- **The CGA keeps all 200 lines.** Four rows can enter per start-address
  change: 8 lines.
- **Camera speed:** 240 lines a second changing the start once a frame, and
  480 if it changes every refresh - the table's whole travel in under a
  second.
- **The cost lands in the blanking**, where a ball near the top of the view
  also has to be written. Two rows there (7.9k clk) plus a ball's box will not
  both fit in 11.5k on an upward scroll, so the frame's scheduler has to
  choose: it is the same deadline test the wheel already makes.

## Not answered here

- A real CGA. The margin on an upward scroll is about 3,600 clocks on this
  emulator.
- The scheduling of those rows against the ball's box, which no probe draws
  yet.
