# Floppy Flipper probe P6: the LED display, its clips and what a frame of it costs

**A measurement, taken 2026-12-22** on branch `floppy-flipper` at `b0619c518`
plus the module and the probe themselves, on MartyPC (the commit pinned in
`tools/martypc/UPSTREAM`), machines `os8088_5150_cga_gla`,
`os8088_5150_herc_gla` and `os8088_xt_vga`: an 8088 at 4.77 MHz with a CGA,
with a Hercules and with a VGA. It serves
`docs/plans/completed/FLOPPY-FLIPPER-PLAN.md` sections 11 and 18.

- The module is `apps/flipper/ffdmd.inc`; its host half is `tools/ffdmd.py`.
- The probe is `tests/ffprobe/ffp3.asm`, driven by
  `python3 tests/ffprobe/ffp3.py time | check | codec | variants | budget`.
- Clocks are CPU clocks between labels, logged by the emulator; the guest
  carries no instrument. Figures are mean / 95th / worst unless said.

**The CGA's and the Hercules's timings are the instrument's real ones. Every
VGA figure is a FLOOR:** MartyPC charges no ISA wait states on that card.

## What was asked

- A display of 64 x 24 dots at 2 bits a dot in one RAM canvas, with a clip
  player, a canvas for text and score, and a writer for each card - in every
  line and in "every other line" form.
- The Video Player's decoder in its minimal form, or something simpler if a
  measurement says so.
- What a clip frame costs to decode and to write, what a full repaint, a
  score update and a message cost, and what budget keeps the display's worst
  game frame near 15,000 clocks on the two 6845 cards.
- Finished frames checked against a host rendering of the same canvas.

## What was done

- **One canvas, two layers.** 384 bytes, 16 a row. The text layer takes the
  canvas calls; a clip decodes into the clip layer; one is shown. A change
  marks its row dirty and records the row's span, its first and last changed
  byte. The writer expands dirty spans only.
- **A canvas byte is four dots and two destination bytes a line on every
  card**, so one unrolled expander (ten bytes of code a canvas byte, through
  a 512-byte table) serves all three:
  - VGA: a span is written twice, under map masks 03h and 0Ch, in DAC
    entries 80, 85, 90 and 95; the second line is a latch copy of the first.
  - CGA: dim is one red pixel of the dot's two, mid red, bright white.
  - Hercules: a dot row is three lines (72 in all). Bright fills the nibble,
    mid is its middle two pixels, dim the middle two on one line.
- **The tables are built at mode set**, from nine bytes a table, into the
  caller's storage; none is in the image.
- **Clips** are the seven under `docs/plans/floppy-flipper/clips/` (206
  frames, all 12 a second) and three made by the tool for what those do not
  exercise: whole rows wiped, a small blob, a scroller.
- **A frame record** is a mask of the rows it changes, a span a row, and then
  either the Video Player's lists (SPEC.md 98.1.3 with 98.1.3.2.4's list
  map, written by `tools/os88vid.py`'s own `to_lists`, used as a library and
  not modified) or the spans' bytes raw. The encoder takes whichever its
  cost model says is fewer clocks, a frame at a time.
- **The frame check** stopped the guest once a clip frame, compared its clip
  layer with the host's own decode, and compared the emulator's finished
  frame with a rendering made in Python from that canvas.

## What was found

### Sizes

| | bytes |
|---|---|
| the module, all three cards | 2,882 |
| ...one card: CGA / VGA / Hercules | 2,627 / 2,652 / 2,701 |
| of it: the lists' decoder | 510 |
| the font, 59 characters of 5 x 7 | 413 |
| the expander and its entry table | 195 |
| the canvas calls and text | 608 |
| the player and the frame walk | 402 |
| storage the caller gives (two layers, spans, tables) | 2,271 |
| the seven clips, as one blob | 27,689 |
| ...a second of clip, lightest to heaviest | 334 (launch) to 3,209 (wormhole); 1,609 over all |

### The encoding

Decode clocks a frame, and stream bytes, over all ten clips (310 frames),
on the CGA 5150:

| | decode | stream bytes | decoder bytes |
|---|---|---|---|
| the Video Player's lists | 7,889 / 14,332 / 17,223 | 38,167 | 510 |
| raw spans | 8,241 / 15,657 / 18,310 | 36,004 | 0 (it is the walk) |
| the cheaper of the two, a frame at a time | 7,818 / 14,470 / 17,026 | 36,266 | 510 |

| a poke list's round | decoder bytes | decode, mean |
|---|---|---|
| 1 (as built) | 510 | 7,926 |
| 4 | 1,022 | 7,947 |
| 8 (the Video Player's) | 1,416 | 7,999 |

- **The lists are kept, and they are not the win the Video Player gets from
  them.** At 384 bytes they decode 4% faster than raw spans and are 6%
  larger. The reason is in the fit below: over half of a frame's decode is
  the walk of its rows, which both forms pay.
- **The port holds its ancestor's figures.** The lists fitted at 0.93 of
  what VIDEO-PLAN 2.2's table predicts for them (those were into CGA memory;
  these go to RAM).
- **The round of eight was dropped on the measurement.** A segment here
  holds a few entries, so unrolling saves nothing and costs 906 bytes.
- **A build without the lists** (`FD_NOLISTS`, blob packed `--codec raw`) is
  522 bytes smaller and 4% slower to decode, 9% at the 95th.
- A frame's decode is about 1,884 + 368 a row + 17.4 a span byte raw, and
  2,305 + 254 a row + 0.93 x the lists' own cost listed (rms miss 630
  clocks over 570 frames). The tool's cost model is that fit.

### Decode, by clip

Clocks a clip frame after the first, CGA 5150 (the decode does not touch
the card):

| clip | rows a frame, mean / worst | decode |
|---|---|---|
| launch | 3 / 10 | 3,206 / 4,710 / 6,715 |
| lock | 9 / 19 | 5,745 / 9,015 / 9,418 |
| jackpot | 14 / 24 | 7,922 / 14,539 / 16,563 |
| singular | 15 / 24 | 8,675 / 13,678 / 14,686 |
| blackhol | 16 / 22 | 8,987 / 12,690 / 12,880 |
| tilt | 13 / 18 | 9,683 / 12,404 / 15,104 |
| wormhole | 23 / 24 | 13,741 / 17,206 / 17,981 |

A game frame in which no clip frame is due costs 450 clocks: `fd_tick` 210
and an empty `fd_write` 240.

### Writing

`fd_write` fitted as a + b a row + c a canvas byte (worst miss about 3,000
clocks, a timer tick), and the whole display, 24 rows of 16 bytes:

| card and mode | a | b, a row | c, a byte | the whole display |
|---|---|---|---|---|
| CGA, onto the screen, every line | 1,429 | 717 | 170 | 84.0k |
| CGA, onto the screen, every other line | 1,318 | 573 | 86 | 47.7k |
| CGA, into a RAM image, every line | 1,446 | 864 | 146 | 78.4k |
| CGA, into a RAM image, every other line | 1,353 | 729 | 72 | 46.4k |
| CGA, image and each span copied to the screen, every line | 1,474 | 1,513 | 220 | 121.8k |
| CGA, image and copy, every other line | 1,384 | 1,233 | 106 | 71.6k |
| Hercules, into a RAM image, three lines | 1,378 | 1,036 | 218 | 110.3k |
| Hercules, into a RAM image, two lines | 1,311 | 886 | 145 | 78.2k |
| Hercules, into a RAM image, one line | 1,334 | 723 | 73 | 46.4k |
| Hercules, image and copy, three lines | 1,395 | 1,837 | 334 | 174.5k |
| Hercules, image and copy, two lines | 1,321 | 1,522 | 223 | 123.4k |
| Hercules, image and copy, one line | 1,526 | 1,196 | 111 | 73.0k |
| VGA, every line (a floor) | 1,428 | 1,114 | 181 | 97.4k |
| VGA, every other line (a floor) | 1,378 | 935 | 146 | 80.1k |

- **Every other line halves the bytes and not the rows.** On CGA the whole
  display falls from 84k to 48k, 43% less.
- **On VGA it saves only 18%**, because the second line is a latch copy:
  35 clocks a canvas byte against 146 for the two passes of the first.
- **The copy from a RAM image to the screen costs as much again as half the
  expanding.** "Image and copy" is the probe standing in for the engine's
  ring writer, on a plain screen with no ring to wrap. The rows "into a RAM
  image" go through the probe's own row routine, about 160 clocks a row more
  than the module's alone.
- The expander is 73 clocks a canvas byte a line into RAM and 85 into CGA
  memory.

### Text

| | clocks |
|---|---|
| a pair of characters drawn (the unit: 12 dots, 3 canvas bytes) | 2,500 |
| `fd_clear` and two lines of ten characters drawn | 31,600 |
| a score of ten digits drawn whole | 14,300 |
| a score update, four digits changing: drawn | 7,670 / 9,615 / 9,970 |
| ...then written: CGA screen, every other line / every line | 8,560 / 13,470 |
| ...CGA image and copy, every other line / every line | 14,080 / 21,310 |
| ...Hercules image and copy, one / two / three lines | 14,110 / 21,410 / 28,590 |
| ...VGA, every other line / every line (floors) | 13,870 / 16,660 |

### The budget

`fd_write` takes a budget a call, in canvas bytes with 8 added a row (a row
costs what about 8 of its bytes do, on every card). The probe gave it the
budget in a game frame that decoded nothing and **none in one that
decoded**. Worst game frame, all ten clips:

| card and mode | budget 40 | 64 | 96 | 128 |
|---|---|---|---|---|
| CGA, screen, every other line | - | 9.2k | 11.9k | 14.2k |
| CGA, screen, every line | - | 12.4k | 18.0k | 21.2k |
| CGA, image and copy, every other line | - | 12.9k | 17.6k | 21.4k |
| CGA, image and copy, every line | - | 16.7k | 24.3k | 30.7k |
| Hercules, image and copy, one line | 7.4k | 14.0k | 16.5k | - |
| Hercules, image and copy, two lines | 9.2k | 16.3k | 25.5k | - |
| Hercules, image and copy, three lines | 13.4k | 24.0k | 33.8k | - |

A whole row of 16 bytes is 24 units. So, for a worst writing frame near
15,000 clocks:

| card and mode | budget | whole rows a game frame |
|---|---|---|
| CGA, straight into the screen, every other line | 128 | 5 |
| CGA, straight into the screen, every line | 80 | 3 |
| CGA, image and copy, every other line | 80 | 3 |
| CGA, image and copy, every line | 56 | 2 |
| Hercules, image and copy, one line in three | 64 | 2 to 3 |
| Hercules, image and copy, two lines | 56 | 2 |
| Hercules, image and copy, three lines | 40 | 1 to 2 |

**A frame that decodes is over 15,000 on its own, at its worst, for three of
the seven clips** (tilt 15.1k, jackpot 16.6k, wormhole 18.0k), whatever is
written.

Under those budgets the display falls behind on the busy clips. At 128 on
CGA (30 game frames, 12 clip frames a second), the share of clip frames
whose every row was on the glass before the next frame came:

| clip | whole in time | rows still waiting, mean / worst |
|---|---|---|
| launch | 95% | 0 / 11 |
| lock | 72% | 2 / 12 |
| singular | 31% | 6 / 19 |
| blackhol | 28% | 6 / 17 |
| jackpot | 27% | 9 / 19 |
| tilt | 17% | 7 / 13 |
| wormhole | 0% | 15 / 19 |

Falling behind is not falling out of step: frames decode on time, a row is
always written from the newest canvas, and the writer goes round the rows in
turn, so a late row shows the right picture a little late.

### The frame check

| card | modes | frames checked | wrong frames | wrong pixels | canvases not the host's |
|---|---|---|---|---|---|
| CGA, screen and image-and-copy | 2 x 2 | 1,280 | 0 | 0 | 0 |
| Hercules | 3 | 960 | 0 | 0 | 0 |
| VGA | 2 | 640 | 0 | 0 | 0 |

Each count is every frame of all ten clips plus the text layer shown again
after each. On every card and mode a clip was also held on its last frame,
looped past its end and stopped, with no wrong pixel; on the 6845 cards
those rows were written a line at a time by `fd_xline`, the entry the engine
needs for the Hercules ring. The text demo's canvas matched the host's drawing of the same
strings byte for byte on each card. The check went red once while it was
being written - a Hercules frame read 16 pixels out of place was 913,716
wrong pixels - so it can fail.

## What it means

- **The display fits the frame, and the heavy clips do not fit 15,000
  clocks a game frame on the 6845 cards.** Plan section 6.2.1 leaves, on the
  worst frame with the ball at every refresh, 68k on CGA and 31k on
  Hercules for everything not yet built. A 15k display budget is a fair
  share of that; launch plays inside it on CGA and lock nearly does.
  Wormhole needs more than twice it.
- **What a clip may change is now a number the encoder enforces.** At a
  budget B the allowance a clip frame is B x (game frames a clip frame - 1):
  192 units on CGA at 128, about 69 on Hercules at 64. `tools/ffdmd.py
  --budget` refuses a clip over it and names the frame. Of the seven only
  launch passes at 192; lock is over on two frames of 26.
- **Three ways to get the busy clips in**, for the owner to choose between:
  author them to the allowance; play them only while the ball is held, when
  the ball's own 13k to 29k a frame is free; or give the writer what the
  frame has left instead of a fixed budget, which `fd_write` allows because
  the budget is an argument.
- **Every other line is worth having on the 6845 cards and worth little on
  VGA.** On Hercules it is the difference between 174k and 73k for the
  whole display.
- **Writing straight into the ring is a third cheaper than image and copy**,
  if the engine can do without the display in its RAM image: 573 + 86 a byte
  a row against 1,233 + 106. The cost is the dots under the ball's box and in
  an entering row, which `fd_xline` and `fd_repaint` are there for.
- **A score update is the common case and is 16k to 29k on CGA** by the
  mode, drawn and written in one frame. Drawn in one frame and written in
  the next it is under 15k each on CGA every other line.
- **The estimate in plan section 11 was low.** A full repaint was put at
  60-80k; it is 47k to 122k on CGA and up to 174k on Hercules by the mode.

## What this does not answer

- **VGA on real hardware.** Every VGA figure is a floor.
- **The engine's own ring writer.** The copy was measured on a plain screen;
  a ring adds a wrap test and, on Hercules, three bank addresses a dot row.
- **A display under the ball.** Nothing here restores or redraws a ball; the
  module only reports each row it writes through its row vector.
- **How the modes look on a monitor.** The Hercules's mid shade is two
  pixels of four and reads thin in text; the patterns are nine bytes a table
  and are the art's to choose.
- **kern_mega.** The module writes nothing through CS and adds to no
  segment, but it was run only on the real-mode kernel.
- **A hostile blob.** `fd_start` checks the magic and the clip's number; a
  record's spans and list addresses are trusted. The table file's loader
  must check the chunk, or the tool's output must be the only source.
- **The EGA arm.** No writer was built for it.
