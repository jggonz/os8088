# Floppy Flipper probes P2, P5 and P8: the ring from a flat image, and fine scroll by R5

**A measurement, taken 2026-12-22** on branch `floppy-flipper` at `7fded416c`
plus the probe itself, on MartyPC (the commit pinned in
`tools/martypc/UPSTREAM`), machines `os8088_5150_cga_gla` and
`os8088_5150_herc_gla`: a 5150, 8088 at 4.77 MHz, with a CGA and with a
Hercules. The probe is `tests/ffprobe/ffp2.asm`, driven by
`python3 tests/ffprobe/ffp2.py`. It serves
`docs/plans/completed/FLOPPY-FLIPPER-PLAN.md` section 18.

Unlike the VGA probe's, **these timings are the instrument's real ones**:
MartyPC models both cards cycle by cycle. What it cannot say is how a real
monitor takes a frame whose length changes by a line; that needs the field.

## What was asked

- **P5.** What does an entering row cost when the table is a flat bitmap in
  RAM rather than Bonanza's map of blocks?
- **P8.** Does a Hercules picture larger than a segment stream cleanly?
- **P2.** Does R5, the 6845's vertical total adjust, move the picture a scan
  line at a time on each card?

## What was done

- Event Horizon's reductions (`eh-cga.png`, 320x600 at 2 bits a pixel, 48,000
  bytes; `eh-herc.png`, 640x936 at 1 bit, 74,880 bytes) were each read whole
  into one heap claim.
- The screen is Bonanza's ring: a world row lives at (row bytes x row) mod
  8192 in every bank, and the start address is (row words x top row) mod
  4096. Entering rows are written into the slack, then the probe waits for
  vertical sync and writes the start address and R5.
- The Hercules shows 78 rows (312 lines) of a 640-pixel field: each ring row
  is 5 blank bytes, 80 of picture and 5 blank.
- The host counted CPU clocks between labels, and compared the finished
  frames the emulator rasterised, line against line, to see how far the
  picture had moved.

## What was found

| | CGA | Hercules |
|---|---|---|
| picture loaded and first screen written | 4.1 s of guest time | 5.9 s |
| one entering row (2 lines / 4 lines) | 4,168-4,192 clk | 8,249-8,276 clk |
| two entering rows | 8,088-8,114 clk | - |
| a frame with no row | 181-191 clk | 186-191 clk |
| frame period at half refresh | 157,600-160,900 clk | 187,400-188,500 clk |
| fine scroll ON, camera 1 line a frame | the picture climbs **1 scan line** a frame | **1 scan line** a frame |
| fine scroll OFF, camera a row a frame | 2 scan lines a frame | 4 scan lines a frame |

- **R5 does what the plan hoped, on both cards, on this emulator.** With
  fine scroll on, every compared frame matched the one before it shifted by
  exactly one line, over the whole middle of the screen.
- **A flat image is cheaper than a block map.** Bonanza's row cost 6.9k clk
  on CGA and 11.2k on Hercules; these are 4.2k and 8.3k.
- **The frame period moves with R5**, as it must: the frame is a line or
  three longer or shorter.
- **The large Hercules image streamed correctly** from one claim, found by
  segment arithmetic. That is legal only in real mode; kern_mega needs
  another way.
- **The CGA's red, cyan and white palette appeared** as the art intends (the
  mode register's bit 2).

Two things the probe did badly on purpose or by accident, which the game
must not:

- **A row that crosses the ring's end cost 27,295 clk on CGA**, against
  4,170. The probe writes that one row a byte at a time. Bonanza splits it
  into two `movsw` runs; the game ports that.
- **The CGA's slack is 2.4 rows.** At most two rows can enter per start
  address change, so the camera's top speed is 4 lines a refresh: 240 lines
  a second, and 1.7 seconds to cross the table's 400 lines of travel. The
  Hercules has 13 rows of slack and no such limit.

## What it means for the plan

- **Fine scroll is worth building,** subject to a real monitor's verdict. A
  floppy with both probes exists for that (`tests/ffprobe/ffpdisk.py`).
- **The CGA camera has a speed limit the plan did not know.** Showing 96 rows
  instead of 100 (192 lines, not 200) would leave 6.4 rows of slack and
  treble it, at the cost of 8 lines of view. This is a question for the
  owner.
- **Row cost for the budget:** about 4.2k clk a CGA row pair and 8.3k a
  Hercules row, once the wrapped row is split.

## Not answered here

- A real monitor's behaviour with R5: whether the picture is steady, and how
  the top and bottom edges look as the window moves by up to 1 line (CGA) or
  3 (Hercules).
- Hercules clones, and a CGA mode on an EGA or VGA card.
- The ball's box, which this probe does not draw.
