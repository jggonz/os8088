# FLIPPER-SPEC - Floppy Flipper's contract

**A draft. It pins what milestone E1 implements and reserves what later
milestones need.** Outside SPEC.md on the Regulus and Weave precedent; cited
as `FLIPPER-SPEC N`. The plan is
[plans/FLOPPY-FLIPPER-PLAN.md](plans/FLOPPY-FLIPPER-PLAN.md), the port
inventory [plans/FLOPPY-FLIPPER-REUSE.md](plans/FLOPPY-FLIPPER-REUSE.md).
`apps/flipper/ffabi.inc` holds every number below that two separately built
things share; where this text and that file disagree, the file is the build's
and this text is the defect.

**E1** is: the package, its parts and the table file; Event Horizon shown and
scrolled on VGA, CGA and Hercules by the camera; the ball drawn every
displayed image along a scripted path; palette cycles on VGA; every cost
measured (section 10).

**E2**, as far as it has got (section 12): the model's physics ported line
for line and proved step for step against it; the table file carries
everything the physics reads, written from the model's own files; the game
is played with the real ball and the keys. **Not yet:** the flippers drawn
as sprites (the table's picture still has them painted at rest, so they
strike without being seen to move), a status display, props, the display,
sound.

## 1. Identity and files

| file | what |
|---|---|
| `FLIPPER.O88` | the package: a spine and five parts (section 5). Built by `make flipper` |
| `EVENTHZN.FFT` | Event Horizon's table file (section 6), a sidecar in the package's folder. Built by `tools/fftable.py` |
| `build/flipper{,360}.img` | the package and the table on a floppy of their own, by `make flipperdisk`. No standard image carries the game yet (`apps/RETIRED.txt`, `local`) |

Source is `apps/flipper/`; labels are `ff_` (spine), `ffe_` (engine), `ffv_`
(video modules), `ffl_` (load module). The driver that measures it is
`tests/flipper/ffe1.py`, which is not a suite row.

## 2. Machines and modes

| card | mode | field | refresh | scroll row |
|---|---|---|---|---|
| VGA | `FSXM_MODEX`, then mode 13h's 400-line timing written back: unchained 320x200 in 256 colours (the Video Player's way, SPEC.md 98.1.3.1.1) | 320x200 | 70 Hz | 1 line |
| CGA | `FSXM_CGA320`, mode control 2Eh and colour select 30h: black, light cyan, light red, white | 320x200 | 60 Hz | 2 lines |
| Hercules | `FSXM_HERC`, R6 = 78 and R7 = 83: 312 lines of a 640-pixel field, 40 pixels blank each side | 640x312 | 50 Hz | 4 lines |

- **Choice:** `fsxw_pick` (SPEC.md 53.1.2.1) over those three modes. A
  display offering `FSXM_MODEX` runs the VGA module; else `FSXM_CGA320` the
  CGA module; else the Hercules one.
- **EGA** runs the CGA module until its own arm exists (the plan, section 3).
  Unchecked on an EGA.
- **Refused, with a sentence:** `kern_small` (`OSAPI_KEY_MAP` refuses there,
  SPEC.md 9.7.3) and MCGA (`VID_MCGA`: no start address, SPEC.md 39.35.4).
- **kern_mega:** the shipped build is meant to run there; section 9 lists
  what is not yet proved.

## 3. Coordinates

- **World:** x in pixels 0-319, y in lines 0-599. VGA and CGA show world
  pixels and lines one to one.
- **A pixel is 1.2 times as tall as it is wide.** Motion is kept in **square
  units**: x as the world's, y = world line x 1.2 (0-719). A position is 16.8
  (a word and a fraction byte), a velocity signed 8.8 - `ffsim.py`'s formats.
- **Card lines:** a square y becomes a card line by the card's 16.16 factor
  `FFP_YK`: 600/720 on VGA and CGA, 936/720 on Hercules. Camera lines,
  framings and the ball's line are card lines.
- **Hercules x:** one world pixel is two card pixels, so four world pixels
  are one byte on every card.
- **The camera's line** is the card line at the top of the view, 0 to
  `FFP_MAXLINE`.

## 4. The palette (VGA)

| indices | use |
|---|---|
| 0-63 | table art |
| 64-79 | the ball: 4 materials x 4 shades |
| 80-95 | display shades |
| 96-183 | lamps, two each |
| 184-239 | colour cycles (Event Horizon: six, 56 colours) |
| 240-255 | spare |

A cycle is (base, length, turn, period in frames, the frame of its period it
steps on). `tools/fftable.py` spreads the steps over frames and refuses a
table whose worst frame owes more than 49 colours, which is what one blanking
window takes (probe P3).

## 5. Segments and parts

### 5.1 The parts

| row | part | kind | holds | lifetime |
|---|---|---|---|---|
| - | spine (`flipper.asm`) | primary segment | identity, the window and its callbacks, the bracket, the loop driver, every `OSAPI_*` call, every claim | always |
| 0 | engine (`ffeng.asm`) | `OP_SEG`, in the carve | the frame, the clock and retrace wait, the camera, the path and the ball's pole | always (the carve); a later milestone may make it lazy |
| 1 | VGA video (`ffvga.asm`) | `OP_SEG`, lazy | one card's rows, start address, ball box, palette | fetched at a launch on that card, dropped when the bracket ends |
| 2 | CGA video (`ffcga.asm`) | the same | | |
| 3 | Hercules video (`ffherc.asm`) | the same | | |
| 4 | load (`ffload.asm`) | `OP_SEG`, lazy | the table's directory walk, the ball's pre-shifted copies, the VGA upload | fetched at a launch, **dropped when loading ends** |

Data segments are claims the spine makes at a launch and frees when the
bracket ends: the table image (CGA one, Hercules two), the ball frames
(Hercules two), the two collision maps, and on VGA a 48KB scratch for the
upload.

**Reserved:** a shell part (windowed menus), a rules part from the table
file, sound.

### 5.2 Crossing between parts

A verb is entered by FAR call with **BX = the callee's data segment**; it
saves the caller's DS, loads its own and returns with `retf`
(`FF_VERB_IN`/`FF_VERB_OUT`). Arguments are AX, CX, DX, SI, DI. No module
reads or writes through CS, calls the kernel, or adds to a segment. Crossings
are counted: the engine makes at most 6 an image (section 8.2), none in a
loop.

### 5.3 The module header

| offset | |
|---|---|
| 0 | `'FFM'`, then the kind: `E`, `V` or `L` |
| 4 | byte `FF_ABI` |
| 5 | byte: verbs |
| 6 | word: the module's image and bss, bytes |
| 8 | word offsets of the verbs |
| 32 | a video module's card block (5.6) |

The spine checks magic, kind, ABI and verb count when it binds a part and
refuses the launch with a sentence otherwise.

### 5.4 The engine's verbs

`FFE_INIT` (state from the link block and the table's head; answers the
first top line) and `FFE_FRAME` (one displayed frame; answers go on, leave,
or back to the window). The spine's loop is: `OSAPI_KEY_MAP` into the
engine's 16 bytes, the BIOS's typed keys drained, `FFE_FRAME`.

### 5.5 A video module's verbs - one table for every card

| verb | does |
|---|---|
| `FFV_INIT` | the card's registers after the mode set; its state |
| `FFV_SHOW` | the first picture, whole |
| `FFV_ROWS` | entering rows for the next image's top line, into the ring's slack, before the wait. Nothing on VGA |
| `FFV_FLIP` | the start address, R5 for the fine scroll, and rows beyond the slack. Right after the rise on the 6845 cards; **before the wait** on a card whose block says `FFKF_PRE` (VGA, section 7) |
| `FFV_BALLC` | compose the ball's box off the glass |
| `FFV_BALLW` | write the composed box once |
| `FFV_PAL` | palette steps that are due. Called only when the card block says so |
| `FFV_DONE` | registers home before the mode goes |

The engine never tests which card it is on: what differs is behind these
verbs or is data in the card block.

### 5.6 The card block

The status port, the mask and XOR that make "in the vertical retrace" a set
bit, how many reads running that bit must hold (1 where it is the sync; 6 on
VGA, whose bit is "not displaying" and is also set in every line's blank),
one refresh in PIT counts, and flags: has palette steps (`FFKF_PAL`);
interrupts off from the rise through the palette on every image
(`FFKF_CLI`); `FFV_FLIP` before the wait (`FFKF_PRE`).

### 5.7 The link block

The words the spine fills at each launch, after its last claim, and hands to
`FFE_INIT` and `FFV_INIT`: the modules' segments and code selector, where
the table's head and its chunks are, the framebuffer, the image and ball
segments, the settings, and the video verbs' offsets (`FFL_*`).

**The table's head lives in the engine's own segment** (a 12,288-byte buffer
its header names): the spine reads it there, so the engine reads the camera
record, the pole map and the path through DS, and a launch holds one claim
fewer - an owner may hold 8 (SPEC.md 50), and a Hercules launch holds
exactly 8: the carve, the video module, two collision maps, two ball
segments and the picture's two halves. The load module is dropped before
the picture is claimed for that reason.

### 5.8 Sizes

`tools/ffsize.py` runs in `make flipper`: it prints every part's image and
bss from the module's own header, **warns at 40KB and fails at 64KB**, and
fails when a module's header does not carry `FF_ABI`. No size is budgeted by
hand.

### 5.9 Duplication

The same tool hashes every run of 8 code lines across `apps/flipper/` and
fails when two different files hold the same run beyond the allowance in
`apps/flipper/ffdup.txt`. The CGA and Hercules modules share `ff6845.inc` as
source, so they hold none.

## 6. The table file

### 6.1 Shape

A **head** - header, directory and the small chunks - then each card's large
chunks, contiguous, each starting on a 1,024-byte boundary and lying in the
order a launch reads them (the ball, then the art). A launch reads the head
in one read (it is at most 12,288 bytes) and then only its own card's chunks,
one `OSAPI_FILE_READ_SEQ` each, so the cursor runs on from one to the next.

### 6.2 The header (32 bytes)

`'FFT1'`, byte `FF_ABI`, byte cards, word chunks, word head length, word
width and height in world units, 16 bytes of name.

### 6.3 A directory entry (16 bytes)

Byte id, byte card (255: every card), byte flags (1: an `OSAPI_DECOMP` LZ4
stream; 2: inline, inside the head), byte sequence, dword file offset, word
bytes stored, word bytes unpacked, two words of the chunk's own. A stored
chunk unpacks to under 64KB and is decoded in place: read to the top of its
destination, decoded down (SPEC.md 20.13.7).

### 6.4 Chunks

| id | chunk | per card | E1 |
|---|---|---|---|
| 1 | `DESC`: the table's lines, the view, the scroll row, framings and every camera constant, in card lines | yes | read |
| 2 | `PAL`: 768 DAC bytes, then the cycles | VGA | read |
| 3 | `ART`: the picture, in bands of under 64KB | yes | read |
| 4 | `BALL`: the ball's frames | yes | read |
| 5 | `POLE`: 2 x 32 x 32 frame numbers | no | read |
| 6 | `PATH`: the scripted path, a development chunk | no | read |
| 16 | `COLL`: #0 the collision map's level 0 (48,000 bytes, a byte a 2x2 cell); #1 level 1 and then the regions grid (12,000 bytes, a byte a 4x4 cell) | no | read |
| 17 | `PROPS`: what the physics reads of the table's props (`FFO_*`), then the patches' bytes (the plunger gate, the seven drop targets) | no | read |
| 22 | `KONST`: the physics constants for the card's step rate (`FFQ_*`) | yes | read |
| 23 | `TRIG`: SIN (1,024 words), ATAN (1,024 bytes), the 64 normals | no | read |
| 24 | `FLIP`: a card's flipper pose frames | yes | reserved |
| 18-21 | rules script, display scenes, music, lamps | | reserved |

### 6.5 Art

- **VGA:** four bands of 150 lines, each four planes of 12,000 bytes, so the
  upload is four block copies a band.
- **CGA:** one band, 48,000 bytes, 2 bits a pixel.
- **Hercules:** two bands of 468 lines (37,440 bytes), 1 bit a pixel, 80
  bytes a line; each is its own claim, so no line is found by segment
  arithmetic.

LZ4 was kept over storing raw: section 10 has the load times.

### 6.6 The ball on VGA

128 pole frames of 16x13 and 24 blur frames of 20x16, as **run lists**: for
each of a frame's four pixel columns mod 4, runs of (row x 80 + address,
length) ended by FFFFh, and the pixel bytes in the same order. Every roll
frame has the same outline, so they share one list.

### 6.7 The ball on CGA and Hercules

In the file: one mask for all roll frames, then each roll frame, then each
blur frame's mask and pixels - 4 bytes a row (5 for blur), frames already
ANDed with their mask. At load the load module writes **four copies of each,
shifted 0 to 3 world pixels, 6 bytes a row**, because a frame is not locked
to the ball's x here as Bonanza's was: 58,702 bytes in one claim on CGA,
65,038 and 29,952 in two on Hercules. The chunk's 22-byte head rides at the
front of the roll segment.

The other way - frames stored once and shifted through a table as they are
drawn - was priced on paper at about 85 clk a byte, 6k clk a CGA ball and
9k a Hercules one against the stored copies' measured blit inside a 9k and
16k compose, and was **not built**: the stored copies are Bonanza's blit
unchanged. It stays the fallback if the memory is wanted back.

### 6.8 The pole and the frame

The ball's orientation is a unit vector in 1.14. Rolling (dx, dy) turns it by
distance / 8 about the axis across the travel. The frame is the pole map's
byte at (z < 0, (y + 1) x 16, (x + 1) x 16). Above 16 pixels an image the
frame is a blur frame, by direction and a variant that never repeats; back
below 13.

### 6.9 The physics's numbers have ONE source

**Nothing the physics or the table needs is typed into assembly.** The
collision maps, the regions grid, the normals and trig tables, every constant
of `ffsim.build_constants(rate)` for the card's step rate (140 a second on
VGA, 120 on CGA, 100 on Hercules), the flippers' geometry, the props'
places and the region ids come out of `docs/plans/floppy-flipper/sim/` - the
files the browser build plays - through `tools/fftable.py` into the table
file at every build. Retuning the model and running `make flipperdisk` is
the whole of a change.

- `apps/flipper/ffabi.inc` holds only the PLACES: one `FFQ name` a constant,
  one `FFO name, bytes` a prop. The tool reads those lines and fills each
  from the model by name.
- **The build fails** when the model has a constant the engine does not
  read, when the engine names one the model lacks, when a value does not fit
  its word, or when an event number, an input bit, a state, a material or
  the grid's size differs from `ffabi.inc`. A model that gains a RULE the
  port lacks and no constant is caught by section 12's trace instead.

## 7. Scrolling

- **VGA:** the table is whole in VRAM from address 0, 80 a line. Lines 600 up
  are the engine's: the compose buffer (56 lines) and two save areas (16
  lines each) that hold the table's pixels under the ball, since the table
  has one copy.
- **VGA's start address is written before the wait**, while the card is
  displaying and not in a retrace: a real PVGA1A takes it as vertical
  blanking begins and MartyPC at the sync, and written then both show it in
  the frame the ball's copy lands in. Written after the edge, one image in
  240 showed the new ball over the old view on MartyPC.
- **CGA and Hercules:** VRAM is a ring of 8,192 bytes a bank. World row R is
  at (row bytes x R) mod 8192 in every bank whatever the scroll; the start
  address is (row words x top row) mod 4096. Row bytes are 80 on CGA and 90
  on Hercules (5 blank, 80 of picture, 5 blank).
- **Order:** entering rows into the slack, the wait, the start address, then
  the ball's box.
- **The CGA's slack holds 2 rows.** A third and fourth are written after the
  sync begins and BEFORE the ball's box - they come from the picture, so the
  other order loses the ball's lines in them - unless the box is at the
  view's top and must lead the beam, when they are the view's bottom rows
  and follow it. While the ball is within `FFP_TOPG` lines of the new view's
  top an upward step is held to the slack (`FFP_SLACK`).
- **So the CGA's camera tops out at 8 lines an image:** 240 lines a second
  with the ball at half refresh, 480 with it at every refresh. A hard flip
  climbs at about 19 lines a frame, so at half refresh the ball outruns the
  view on CGA; it is clipped, not wrong, until the view catches up.
- **Fine scroll** (a setting, off by default): R5 moves the picture by the
  lines of a row not yet scrolled.
- **The ball is clipped to the rows in the ring.** Nothing is written to a
  row that is not in the view.

## 8. The frame

### 8.1 Pacing

A displayed frame is **two refreshes**, held: 35, 30 and 25 a second. The
loop is paced by the sync's rise alone. A frame that runs long takes a third
refresh and is counted as a miss; nothing is skipped or caught up.

### 8.2 Order

An **image** is: the path's step, the camera, `FFV_ROWS`, `FFV_BALLC`, the
wait for a rise, `FFV_FLIP`, the palette and `FFV_BALLW` (the ball first when
its box is near the view's top), then its accounts.

- **Ball at half refresh:** one image a frame, presented at the SECOND rise
  after the last present. Its work may run past the first rise - it has
  nearly two refreshes - and when it does not, the first rise is waited for
  and its blanking window is the palette's. Whether the first rise has
  passed is read off the clock, with a guard band either side of a refresh.
- **Ball at every refresh:** two images a frame, each presented at the next
  rise, and the camera steps with the ball at its second set of speeds.

The camera and the ball always step together. A camera stepping every
refresh under a ball drawn every other one would shake the ball on the glass.

### 8.3 Settings

| key | setting |
|---|---|
| Left Shift, Z | the left flipper |
| Right Shift, slash, M | the right flippers, lower and upper |
| Space, Down | the plunger: hold to charge, let go |
| Left, Right, Up | nudge |
| 1, 2 | the ball at half refresh, or at every refresh |
| S | fine scroll on or off (CGA and Hercules) |
| P | the ball paused |
| T | the scripted path in place of the game (H: at half speed) |
| Esc, F | leave |

The map skips E0 prefixes (SPEC.md 9.7.3), so an enhanced keyboard's grey
arrows read as the keypad's and its fake shifts are not seen at all.

Keys are read once a frame through `OSAPI_KEY_MAP`; a setting changes on a
key's press.

### 8.4 The camera

Constants are the table's (`FFC_DESC`), in card lines.

1. **The goal is a framing** and is kept until the ball is within `KEEP` of
   its edge. A new goal shows the ball now; the ball's place 8 frames ahead
   only picks between those.
2. **A move** runs at the speed for its distance (`FAR`, `SPEED`), raised to
   the fixed speed at or above the ball's own while the ball goes the same
   way.
3. **Following** starts when the ball is within `EDGE` of the view's edge and
   heading for it, runs at the fixed speed at or above the ball's (the chase
   speed once the ball is within `SHOW` of the edge), and ends when the ball
   is `EDGE2` inside or turns back.
4. **No move against the last move** within `TURN` frames, and none toward a
   framing while the ball goes the other way.
5. **It never cuts to the ball.** The browser model snapped the view to a
   ball that had left it and then walked back to a framing, which is the
   judder the owner saw; here a ball outside the view is followed at the
   chase speed until it is back.

### 8.5 Interrupts and the clock

The bracket is plain: IRQ0 stays at 18.2 Hz. PIT channel 0 counts down 65,536
a tick (the kernel's mode 2), and `ffe_clk` - Bonanza's `bz_clk_sample` -
counts a reload whenever a sample reads higher than the last, so two samples
must be under a tick (262k clk) apart; it is sampled at every rise.
`ffe_vr` itself spins with no sample in it and is bounded by a count of
reads. Interrupts are off only from the rise through the first write when
the ball is near the view's top, and on VGA through the palette.

## 9. kern_mega

Kept: no write through CS, no compiled or self-modifying code, no segment
arithmetic (the Hercules image is two claims), far calls through the parts
standard's code selector, segments asked for after the last claim of a
launch.

Owed before it is called working there:

1. Nothing has run on kern_mega or Bochs.
2. The lazy parts' code selectors (`op_cseg` of a fetched part) are untried.
3. The claims of a launch are pinned; the carve is declared movable and the
   spine binds the engine again when it moves, which no compaction has
   exercised.
4. `OSAPI_DECOMP` into a claim above 1MB is untried, and so is a 65,038-byte
   claim's last paragraph as a selector's limit (the Hercules roll frames).
5. The spine calls `OSAPI_KEY_MAP` with DS set to the engine's segment, so
   the map lands where the engine reads it. That DS is a claim's selector on
   kern_mega; untried.

## 10. Measured

`python3 tests/flipper/ffe1.py` boots each card on MartyPC, starts the game
and counts CPU clocks between the engine's labels by logged breakpoints, so
the guest carries no instrument. Taken 2026-12-22 on `os8088_xt_vga`,
`os8088_5150_cga_gla` and `os8088_5150_herc_gla`, over one loop of the
scripted path (378 frames) at each ball rate. **VGA figures are floors**:
MartyPC's VGA charges no ISA wait states. CGA and Hercules are timed
faithfully.

Clocks a frame, mean / 95th percentile / worst:

| part | VGA, half | VGA, every | CGA, half | CGA, every | Hercules, half | Hercules, every |
|---|---|---|---|---|---|---|
| keys | 1.8k / 1.8k / 4.5k | the same | 1.8k / 1.8k / 1.8k | 1.8k / 1.8k / 4.5k | 1.8k / 1.8k / 4.5k | the same |
| path and pole | 5.7k / 7.3k / 8.3k | 11.1k / 13.0k / 15.1k | 5.8k / 7.3k / 8.4k | 11.1k / 12.7k / 15.2k | 5.7k / 7.2k / 8.3k | 11.1k / 13.0k / 15.2k |
| camera | 1.6k / 2.1k / 4.6k | 3.0k / 4.1k / 6.2k | 1.6k / 2.0k / 4.4k | 2.9k / 4.1k / 5.9k | 1.5k / 2.0k / 3.7k | 2.9k / 4.1k / 5.8k |
| rows before the wait | 0.3k | 0.5k | 3.8k / 8.6k / 11.3k | 5.0k / 17.1k / 19.8k | 9.4k / 72.4k / 76.3k | 11.2k / 68.4k / 87.6k |
| ball compose | 21.4k / 25.9k / 28.0k | 39.5k / 43.7k / 45.6k | 9.2k / 13.8k / 16.1k | 21.4k / 24.5k / 26.2k | 15.8k / 19.4k / 21.5k | 29.2k / 33.3k / 36.4k |
| rows after the sync | none | none | 1.3k / 8.0k / 10.8k | 1.7k / 16.1k / 18.8k | none | none |
| palette | 3.1k / 3.6k / 5.9k | 3.1k / 3.6k / 4.8k | none | none | none | none |
| ball write | 3.3k / 5.9k / 8.1k | 5.2k / 7.2k / 8.3k | 3.5k / 6.5k / 11.3k | 7.8k / 10.3k / 14.2k | 6.5k / 9.7k / 12.4k | 11.2k / 15.5k / 18.8k |
| **idle, mean** | 90.9k | 68.7k | 130.6k | 104.5k | 145.1k | 117.1k |
| **idle, least** | 80.5k | 56.0k | 108.9k | 68.1k | 66.7k | 31.3k |
| frame | 136.2k | 136.2k | 159.3k | 159.3k | 187.7k | 187.7k |
| frames that missed a retrace | 0 of 383 | 0 of 383 | 0 of 374 | 0 of 384 | 0 of 384 | 0 of 385 |

- **Every checked frame was right.** 239 consecutive images at each rate on
  each card, and 239 more with the fine scroll on CGA and on Hercules, each
  finished frame compared pixel for pixel with the table's picture and the
  ball's frame at the place the guest reported: 0 wrong pixels in all 1,912.
- **Load, Enter to the first frame:** VGA 11.8 s (7.9 s in 6 reads, 2.4 s in
  `OSAPI_DECOMP`), CGA 6.3 s (3.2 s in 3 reads, 0.6 s), Hercules 9.1 s (4.5
  s in 4 reads, 0.9 s). The same VGA art read raw took 17.7 s by itself
  (probe P1); the file's LZ4 is why it does not.
- **Ports beside their ancestors:** a CGA entering row is 4.2k clk (the
  probe 4.2k, Bonanza 6.9k) and one that crosses the ring's end about 7k
  (the probe 27k); a Hercules row 8.0k (the probe 8.3k, Bonanza 11.2k); two
  CGA rows after the sync 8.0k (the probe 7.9k); a palette colour 114 clk
  (the probe 114); the CGA box write 3.5k mean (Bonanza 4.1k, for smaller
  boxes); the CGA compose 9.2k mean (Bonanza 11.5k a frame).
- **Dearer than hoped:** the VGA compose (four latch copies and 52 runs,
  21k as a floor, where the plan guessed 10-17k) and the pole's twelve
  multiplies (5.7k an image). Neither has an ancestor; both are the first
  things to tune.
- **The Hercules camera's chase** writes 9 rows before one wait, 72k clk.
  It fits at half refresh; at every refresh the worst image left 31k.

## 11. Reserved for later milestones

The flippers' pose frames and their draw, the wheel and the prop catalogue's
verbs, the palette wheel's lamps and moods, the display, the rules as a
compiled script (the model's are ported as assembly for now, section 12),
sound, the shell's pages, settings and scores in `SYSTEM\APPDATA`, the EGA
arm. Each gets its section here before its code.

## 12. The physics

### 12.1 The model is the specification

`docs/plans/floppy-flipper/sim/ffsim.py` is the specification and
`apps/flipper/ffphys.inc` its port: one routine a method of `ffsim.Sim`
under the same name with `ffp_` in front, one variable a field with `ffs_`
in front, so a diff against the model reads. The rules are
`apps/flipper/ffrules.inc` (`ffp_rules`), a stand-in for the compiled script:
they are inside the model's step, write state the physics reads and are in
the snapshot.

- **Formats** are the model's: positions 32-bit signed 16.8 in square units,
  velocities signed 8.8 words, angles 1,024ths of a turn, normals 1.14, a
  product 16 x 16 to 32 signed, scaled down rounded (`r14`, `r16`, `r8`) or
  toward zero (`shr`).
- **The flipper's stroke and range are three routines** and nothing else:
  `ffp_flippers_move`, `ffp_flipper_cap` and `ffp_flipper_power`.
- **A displayed frame is a whole number of steps** (`FFQ_STEPS`, 4 on every
  card), never caught up from a clock; with the ball at every refresh an
  image is half of them. Each image's steps take the keys read at the
  frame's start.

### 12.2 The proof

`python3 tests/flipper/ffe2.py` plays the model's own autoplayer's games
through the model and through the guest and requires **every one of 17
values after every step** to be the same: the model's 16-integer snapshot
and the step count. A mismatch is a bug in the port; there is no tolerance.
The guest is the TEST engine (`make FFTEST=1`, into `build/fftest/`), which
runs batches of steps from input bytes the host writes into it and logs each
step's snapshot; the shipped engine has none of that.

### 12.3 What is measured

`ffe2.py --cost` times a step by logged breakpoints; `ffe2.py --frames`
replays a played game through the real frame loop, an input a frame, and
reports the frame's parts, the retraces missed, the guest's state against
the model's, and the camera's reversals (two or more inside 12 frames is the
judder the browser build had).

### 12.4 Measured, 2026-12-22 (MartyPC; VGA figures are floors)

- **The trace:** 30,000 steps on each card - 140 steps a second on VGA, 120
  on CGA, 100 on Hercules - with every one of the 17 values the same after
  every step: 90,000 steps, 26 to 30 of the model's 38 kinds of event. An
  earlier model version matched over 60,000 steps on VGA. Through the real
  frame loop the guest's state equalled the model's at the end of every
  replayed script on every card at both ball rates.
- **A step costs far more than the plan hoped** (it hoped for well under
  Bonanza's 10k). On the CGA machine, CPU clocks, mean / 95th / worst:
  free flight 13.5k / 17.1k / 23.0k; a wall, kicker or target met 17.7k /
  20.6k / 25.4k; a flipper struck 27.1k / 34.0k; the ball held 3.6k. A
  free-flight step's 13.5k is 2.5k before the ball's step (the three
  flippers' strokes, the timers, the spinners), 3.5k of forces and the move,
  2.8k of the three flippers' tests, 3.8k of the moon, the pinch test, the
  region and its chain of cases, and 0.9k of rules. None of it is a
  multiply-heavy inner loop; it is many small steps with memory operands.
- **A frame with the physics in it** (a replayed game, 768 frames; no
  flipper is drawn yet). The model's steps, clocks a frame mean / worst: VGA
  53.5k / 110k, CGA 52.1k / 113k, Hercules 58.0k / 107k.

| | VGA, half | VGA, every | CGA, half | CGA, every | Hercules, half | Hercules, every |
|---|---|---|---|---|---|---|
| idle, mean | 46.9k | 48.8k | 78.5k | 58.8k | 84.7k | 66.5k |
| idle, least | 5.4k | 2.6k | 13.9k | 5.1k | 1.2k | 6.0k |
| frames that missed a retrace, of 768 | 7 | 212 | 1 | 13 | 6 | 50 |

- **So the ball at every refresh does not hold** with the physics as ported,
  and half refresh misses about one frame in a hundred on VGA and Hercules.
  The step is the first thing to optimise, and it can be done without
  changing a result: skip the three flippers' tests when the ball is above
  all their boxes, keep the cell of the move for the pinch test when nothing
  moved the ball since, share one row product between the cell and the
  region, dispatch the region's cases through a table, and take a resting
  flipper with its key up in one test.
- **The camera** over those frames: 10 to 14 reversals in 768, never two
  inside 12 frames, on every card at both rates.
- **Load** with the collision maps: CGA 8.4 s from Enter to the first frame
  (4.7 s in 5 reads, 1.2 s unpacking).

