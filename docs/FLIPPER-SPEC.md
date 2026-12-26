# FLIPPER-SPEC - Floppy Flipper's contract

**What the game does and what its pieces promise each other.** Outside SPEC.md on
the Regulus and Weave precedent; cited as `FLIPPER-SPEC N`. How it was built is
[HOW-FLIPPER-WAS-BUILT.md](HOW-FLIPPER-WAS-BUILT.md), the plan it was built to
[plans/completed/FLOPPY-FLIPPER-PLAN.md](plans/completed/FLOPPY-FLIPPER-PLAN.md), the port
inventory [plans/completed/FLOPPY-FLIPPER-REUSE.md](plans/completed/FLOPPY-FLIPPER-REUSE.md),
and what is still open [plans/FLOPPY-FLIPPER-NEXT.md](plans/FLOPPY-FLIPPER-NEXT.md).
`apps/flipper/ffabi.inc` holds every number below that two separately built
things share; where this text and that file disagree, the file is the build's
and this text is the defect.

**How to read it.** The sections are in the order they were written, one or more a
milestone (E1 to E14, then named rounds), and a later one overrules an earlier one
where they meet. A measurement is of its own day and build, and so is a "not run" or
"not done" beside it: 9, 79, 97.7 and NEXT say what stands. For the game as it stands
begin with 84 and 85 (one engine, each table's code in its file), then 8 (the frame),
55, 86 and 107 (the displays), 57 (the window), 64 (attract), 66 (help), 67 (the
half-step scroll), 89 to 93 (the speed round), 95 (scores and options), 99 to 101
(the flip, the keys and the ball's rate), 110 to 116 (ESCAPEMENT) and 117 (how the
files are packed).

## 1. Identity and files

| file | what |
|---|---|
| `FLIPPER.O88` | the package: a spine and five parts (section 5), with nothing of any table in it (section 84). Built by `make flipper` |
| `EVENTHZN.FFT` | Event Horizon's table file (section 6), its code included (section 85), beside the package. Built by `tools/fftable.py` |
| `640K.FFT` | 640K's, by `tools/ffk640.py` (section 71) |
| `ESCAPE.FFT` | ESCAPEMENT's, by `tools/ffesc.py` (section 112) |
| `FLIPPER.CFG` | the settings and every table's three best scores, in `SYSTEM\APPDATA` on the game's own disk (sections 57.4, 95.4) |

**The disks** (every name fits 8.3, so the build's name is the release's):

| built by | image | holds |
|---|---|---|
| `make flipperdisk` | `event360.img`, `640k-360.img`, `escap360.img` | the game and one table, 360KB: Event Horizon, 640K, ESCAPEMENT |
| | `flip-720.img` | the game and all three, 720KB |
| `make flippertall` | `flip-144.img`, `flip-120.img` | the game and all three, 1.44MB and 1.2MB; on demand, in no release |

`flipperdisk`'s four are in the release's zip, in `PROGRAMS/FLIPPER/`, and required
there (`.claude/skills/release-os8088/mkzip.py`); Setup's catalog offers them; and the
live USB and CD and the Setup USB and CD have the game and the three tables in
`FLIPPER/`. A plain `make` builds none of it: the table files want Pillow and numpy.
(`escape-t720.img`, ESCAPEMENT on a 720KB disk, is a test's.)

Source is `apps/flipper/`; labels are `ff_` (spine), `ffe_` and `ffp_` (engine),
`ffv_` (video modules), `ffl_` (what a launch alone needs, in the spine since 93.3)
and `ffw_` (the window); a table's own are `ffx_`, `ffk_`, `ffz_`. The checks are
`tests/flipper/`, soak rows `flipper-*` (68.3, 97).

## 2. Machines and modes

| card | mode | field | refresh | scroll row |
|---|---|---|---|---|
| VGA | `FSXM_MODEX`, then mode 13h's 400-line timing written back: unchained 320x200 in 256 colours (the Video Player's way, SPEC.md 98.1.3.1.1) | 320x200 | 70 Hz | 1 line |
| CGA | `FSXM_CGA320`, mode control 2Eh and colour select 30h: black, light cyan, light red, white; R6 = 96 and R7 = 110 (section 49) | 320x192 of the mode's 200 | 60 Hz | 2 lines |
| Hercules | `FSXM_HERC`, R6 = 78 and R7 = 83: 312 lines of a 640-pixel field, 40 pixels blank each side | 640x312 | 50 Hz | 4 lines |

- **Choice:** `fsxw_pick` (SPEC.md 53.1.2.1) over those three modes. A
  display offering `FSXM_MODEX` runs the VGA module; else `FSXM_CGA320` the
  CGA module; else the Hercules one.
- The CGA's colours above are Event Horizon's. A table names its own two registers
  (82, 112).
- **EGA** runs the CGA module, with the EGA's own registers where the two cards
  differ (section 97.6): it has no arm of its own. No fine scroll. Checked on
  86Box alone.
- **Refused, with a sentence:** `kern_small` (`OSAPI_KEY_MAP` refuses there,
  SPEC.md 9.7.3) and MCGA (`VID_MCGA`: no start address, SPEC.md 39.35.4).
- **kern_mega:** the same build runs there: all three tables have played
  on a VGA; section 9 has what has run and what has not.

## 3. Coordinates

- **World:** x in pixels 0-319, y in lines 0-599 (the numbers here are a 600-line
  table's; ESCAPEMENT has 640: section 110). VGA and CGA show world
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
| 240-255 | Event Horizon's spare; its help pages take 240 to 243 while they are up |

*(This is Event Horizon's map. 640K's looks are section 82's, ESCAPEMENT's split
palette 111's.)*

A cycle is (base, length, turn, period in frames, the frame of its period it
steps on). `tools/fftable.py` spreads the steps over frames and refuses a
table whose worst frame owes more than 49 colours, which is what one blanking
window takes (probe P3). *(Section 54: a "frame" here is TIME - two
refreshes - not an image presented, and a step is never more than an image
late.)*

## 5. Segments and parts

### 5.1 The parts

*(As it is since sections 84 and 93: every part is lazy, so there is no carve, and
there is no load part.)*

| row | part | kind | holds | lifetime |
|---|---|---|---|---|
| - | spine (`flipper.asm`) | primary segment | identity, the window and its callbacks, the bracket, the loop driver, every `OSAPI_*` call, every claim | always |
| 0 | engine (`ffeng.asm`) | `OP_SEG`, lazy | the frame, the clock and retrace wait, the camera, the physics, the displays' director, attract; and the room a table's code and head are put in (85.3) | made ready while the window stands, or fetched by the first launch (93.4); kept from game to game while the window is up |
| 1 | VGA video (`ffvga.asm`) | the same | one card's rows, start address, ball box, palette, help's drawing | made ready or fetched for a launch on that card, dropped after the game |
| 2 | CGA video (`ffcga.asm`) | the same | | |
| 3 | Hercules video (`ffherc.asm`) | the same | | |
| 4 | shell (`ffshell.asm`) | the same | the desktop window: its face, its controls, a table's picture (section 57) | fetched for the window; stays through a game unless the launch wants its memory or its claim (93.5) |

What a launch alone needs - the directory's walk, the ball's shifted copies, the VGA's
upload, the table's linker, the unpacker - is `ffload.inc` and `ffunz.inc` in the spine.
The rules are the table's own code (85), the sound is the spine's (14, 28).

Data segments are claims the spine makes at a launch and frees when the
bracket ends: the table image (CGA one, Hercules two), the ball frames
(Hercules two), the two collision maps, and on VGA a staging buffer, given back
when the table is in video memory (93.2). Section 77 has them by table.

### 5.2 Crossing between parts

A verb is entered by FAR call with **BX = the callee's data segment**; it
saves the caller's DS, loads its own and returns with `retf`
(`FF_VERB_IN`/`FF_VERB_OUT`). Arguments are AX, CX, DX, SI, DI. No module writes
through CS or adds to a segment, and none but the shell calls the kernel. Crossings
were counted: 6 an image at first (section 8.2); what has been added since (the late
pass, the half-steps, rows ahead) is called in the time an image has left.

### 5.3 The module header

| offset | |
|---|---|
| 0 | `'FFM'`, then the kind: `E`, `V` or `S` (the shell) |
| 4 | byte `FF_ABI` |
| 5 | byte: verbs |
| 6 | word: the module's image and bss, bytes |
| 8 | word offsets of the verbs |
| 44 | a video module's room for the help pages: word offset, word bytes (`FFM_HROOM`, section 66) |
| 48 | a video module's card block (5.6) |

The spine checks magic, kind, ABI and verb count when it binds a part and
refuses the launch with a sentence otherwise.

### 5.4 The engine's verbs

`FFE_INIT` (state from the link block and the table's head; answers the
first top line) and `FFE_FRAME` (one displayed frame; answers go on, leave,
or back to the window). The spine's loop is: `OSAPI_KEY_MAP` into the
engine's 16 bytes, the BIOS's typed keys drained, `FFE_FRAME`. (`ffabi.inc` has all
that a frame answers: the pause, the sound's keys, a new game, the effect, the song.)

### 5.5 A video module's verbs - one table for every card

| verb | does |
|---|---|
| `FFV_INIT` | the card's registers after the mode set; its state |
| `FFV_SHOW` | the first picture, whole |
| `FFV_ROWS` | entering rows for the next image's top line, into the ring's slack, before the wait. Nothing on VGA |
| `FFV_FLIP` | the start address, R5 for the fine scroll, and rows beyond the slack. Right after the rise on the 6845 cards; **before the wait** on a card whose block says `FFKF_PRE` (VGA, section 7) |
| `FFV_BALLC` | compose the ball's box off the glass |
| `FFV_BALLW` | write the composed box once |
| `FFV_PAL` | palette steps that are due: the tick is told the refreshes that have gone (section 54). Called only when the card block says so |
| `FFV_DONE` | registers home before the mode goes |
| `FFV_POSE` | a flipper is to be shown in another pose (section 13). Asked before the image it changes in is composed |
| `FFV_DSHOW`, `FFV_DTEXT`, `FFV_DCLIP` | the display (section 15) |
| `FFV_COMMIT`, `FFV_WCAL` | the wheel's: a pose on the glass now, and that path timed (section 19) |
| `FFV_PEEK` | the VGA's bands shown as they arrive (section 20) |
| `FFV_DLATE` | both displays in the time a frame has left before its sync (section 55) |
| `FFV_HALF` | the ring cards' half-steps, and their rows ahead (sections 67, 90) |
| `FFV_HELP` | the help pages, from the spine's own loop (section 66) |

The engine never tests which card it is on: what differs is behind these
verbs or is data in the card block.

### 5.6 The card block

The status port, the mask and XOR that make "in the vertical retrace" a set
bit, how many reads running that bit must hold (1 where it is the sync; 6 on
VGA, whose bit is "not displaying" and is also set in every line's blank),
one refresh in PIT counts, and flags: has palette steps (`FFKF_PAL`);
interrupts off from the rise through the palette on every image
(`FFKF_CLI`); `FFV_FLIP` before the wait (`FFKF_PRE`).

**The VGA's 6 is the least, not the number.** A line's blank is 6.4 us, and on a
486 six reads are less: any line was taken for the retrace. `FFV_INIT` times the
loop on the PIT (`ffv_vrcal`, once a launch, in the room the cover's map takes
afterwards) and writes the reads that take 12 us into the block, 6 at the least and
255 at the most, before the engine copies it; help reads the block itself. A
4.77 MHz machine keeps 6. A hold of 1 is the sync's own bit and stays 1.
On 86Box's 486DX2-66 with a VLB GD5428 (`vm/486-vlb`), Event Horizon:

| | hold | frames a second, every refresh / half | the model's speed |
|---|---|---|---|
| 6 reads and 8,192 | 6 | 5,140 / 43 | 147 times / 1.23 times |
| by time | 28 | 35.0 / 35.0 | 1.00 / 1.00 |

### 5.7 The link block

The words the spine fills at each launch, after its last claim, and hands to
`FFE_INIT` and `FFV_INIT`: the modules' segments and code selector, where
the table's head and its chunks are, the framebuffer, the image and ball
segments, the settings, where this card's `FLIP` chunk is, the spine's key
sampler as a far pointer with the spine's data segment (`FFL_KCB`, `FFL_SCS`,
`FFL_SDS`: section 27; offset 0 in real mode, section 100), the video verbs'
offsets, and whether the CGA's module runs on an EGA (`FFL_*`).

**The table's head lives in the engine's own segment** (at the far end of the
room its header names, `FFE_TABP`: section 85.3): the spine reads it there, so the engine reads the camera
record, the pole map and the path through DS, and a launch holds one claim
fewer. An owner may hold 8 (SPEC.md 50) and a Hercules launch comes to that, which
is why several chunks ride one claim (31, 56, 90) and why the shell gives its own up
there (93.5).

### 5.8 Sizes

`tools/ffsize.py` runs in `make flipper`: it prints every part's image and
bss from the module's own header, **warns at 40KB and fails at 64KB**, and
fails when a module's header does not carry `FF_ABI`. No size is budgeted by
hand.

### 5.9 Duplication

The same tool hashes every run of 8 code lines across `apps/flipper/` and
fails when two different files hold the same run beyond the allowance in
`apps/flipper/ffdup.txt`. The CGA and Hercules modules share `ff6845.inc` as
source, so they hold none; what is allowed is between the three tables' steps.

## 6. The table file

### 6.1 Shape

*(Section 93.2: a card's chunks are packed in GROUPS, one read each. Section 102: nothing lies between them, the head's chunks are packed with the code, and some chunks are stored by columns.)*

A **head** - header, directory and the small chunks - then each card's large
chunks, contiguous, each starting on a 1,024-byte boundary and lying in the
order a launch reads them (the ball, then the art). A launch reads the head
in one read (it is at most `FFE_HEADSZ`, 21,504 bytes since section 62) and then only its own card's chunks,
one `OSAPI_FILE_READ_SEQ` each, so the cursor runs on from one to the next.

### 6.2 The header (36 bytes)

`'FFT1'`, byte `FF_ABI`, byte cards, word chunks, word head length (as it is in
memory: section 102.1), word width and height in world units, 16 bytes of name, word
`FFT_SUM` (it makes the header's and the directory's words add up to 0), then
`FFT_NEED`: a byte a card, what a launch claims in units of 2KB without the
engine, and a byte, the KB of a launch's first read (section 85.3).

### 6.3 A directory entry (18 bytes)

Byte id, byte card (255: every card), byte flags, byte sequence, dword file offset,
word bytes stored, word bytes unpacked, two words of the chunk's own, word `FFD_SUM`,
the stored bytes as words added up (85.5). The flags (`FFDF_*`): 1, packed by
`tools/ffpack.py` (117); 2, inline, inside the head; 4, a launch's read begins here
(102.2); bits 3 to 7, a turned chunk and the bytes of its list (102.3). A stored
chunk unpacks to under 64KB and is unpacked from where it was read, or over itself.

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
| 24 | `FLIP`: where a card's flipper poses are and how big (`FFJ_*`, section 13). The poses themselves ride with the art: one more `ART` band on VGA, the tail of the last band on the others | yes | read |
| 28 | `HELP`: the help pages (section 66) | no | read when H is pressed |
| 29 | `CODE`: the table's own code and its fixups (section 85), the first behind the head | no | linked at a launch |
| 19 | `SCENES`: #0 the display's words, #1 the clips and a table's own pages (sections 15, 29, 86) | no | read |
| 20 | `MUSIC`: where the bank and the songs are, and what the music does at an event (section 14) | no | read |
| 25 | `SFX`: an event's effect and priority (section 14) | no | read |
| 27 | `ATTRACT`: the show between games (section 64) | no | read |
| 18, 21 | reserved for a rules script and a lamp list; neither was made (85, 16) | | |
| 26 | `SHOT`: the table's picture for the desktop window (section 57.2) | one a desktop | read by the window, by no launch |

### 6.5 Art

- **VGA:** four bands of a quarter of the table each (150 lines, 48,000 bytes, of a
  600-line one), IN PIXEL ORDER - a
  byte a pixel, as the picture has them - and the upload deals them out to
  the four planes (section 56: the same bytes as four planes one after
  another, which is what this was, pack 45% bigger). A fifth band is not
  picture: it is the flippers' poses, uploaded by the same loop to VRAM line
  688, under the compose buffer and the save areas (section 13); a sixth is
  the side art.
- **CGA:** one band, 48,000 bytes, 2 bits a pixel.
- **Hercules:** two bands, of 488 and 448 lines, 1 bit a pixel, 80 bytes a
  line; each is its own claim, so no line is found by segment arithmetic.
  They part on a whole scroll row that no sprite's box and no display lies
  across (`tools/fftable.py` chooses it), and the second's claim has the
  clips behind it (section 56).

LZ4 was kept over storing raw: section 10 has the load times. (Since section 117 it is
the game's own packer.)

### 6.6 The ball on VGA

*(Section 89: a roll frame has no list, it is straight code; a blur frame is rectangles.)*

128 pole frames of 16x13 and 24 blur frames of 20x16, as **run lists**: for
each of a frame's four pixel columns mod 4, runs of (row x 80 + address,
length) ended by FFFFh, and the pixel bytes in the same order. Every roll
frame has the same outline, so they share one list.

### 6.7 The ball on CGA and Hercules

In the file: one mask for all roll frames, then each roll frame, then each
blur frame's mask and pixels - 4 bytes a row (5 for blur), frames already
ANDed with their mask. At load `ffl_v_shift` writes **four copies of each,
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

*(Section 92.2: the turn is three shears now.)*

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
- 640K and ESCAPEMENT are the same, from `k640/ksim.py` and `esc/esim.py` through their
  own tools; the places one table alone has are in its half of the list
  (`ffeha.inc`, `ffk640a.inc`, `ffesca.inc`).

## 7. Scrolling

*(The CGA shows 96 rows, its slack holds 6 and its view moves 16 lines an image up, 24 down: section 49 replaces the three CGA paragraphs below.)*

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
- *(Section 90: the ring keeps what it holds, and rows are written ahead of the view.)*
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
- **Fine scroll** (a setting, on by default: 65): R5 moves the picture by the
  lines of a row not yet scrolled. It shows in half-steps at half refresh (67) and
  in the camera's own steps, by lines, at every refresh (101.4).
- **The ball is clipped to the rows in the ring.** Nothing is written to a
  row that is not in the view.

## 8. The frame

### 8.1 Pacing

A displayed frame is **two refreshes**, held: 35, 30 and 25 a second. The
loop is paced by the sync's rise alone. A frame that runs long takes a third
refresh and is counted as a miss. The model's steps are time's all the same: what a
late frame did not take is made up for in the next ones (section 99.2).

### 8.2 Order

An **image** is: the model's steps (or the path's), the camera, `FFV_POSE`
for a flipper whose pose changed, `FFV_ROWS`, `FFV_BALLC`, the wait for a
rise, `FFV_FLIP`, the palette and `FFV_BALLW` (the flippers' lines, then the
ball; the ball first when its box is near the view's top), then its
accounts. *(Since: the displays in what is left before the wait, 55; rows ahead of the
view, 90; the ring cards' half-steps, 67.)*

- **Ball at half refresh:** one image a frame, presented at the SECOND rise
  after the last present. Its work may run past the first rise - it has
  nearly two refreshes - and when it does not, the first rise is waited for
  and its blanking window is the palette's. Whether the first rise has
  passed is read off the clock, with a guard band either side of a refresh.
- **Ball at every refresh:** two images a frame, each presented at the next
  rise, and the camera steps with the ball at its second set of speeds.

The camera and the ball always step together. A camera stepping every
refresh under a ball drawn every other one would shake the ball on the glass.
A half-step of the view is a half-step of the ball too (section 67).

### 8.3 Settings

| key | setting |
|---|---|
| Left Shift, Z | the left flipper |
| Right Shift, slash, M | the right flippers, lower and upper |
| Space, Down | the plunger: hold to charge, let go (640K, which has none: Turbo) |
| Left, Right, Up | nudge |
| 1, 2 | the ball at half refresh, or at every refresh |
| S | fine scroll on or off (CGA and Hercules) |
| P | the pause (section 21) |
| N, U | the sound's device; the music on or off (section 14) |
| L | the displays' lines: every one, every other, and on the Hercules one in three |
| H | the help pages (section 66) |
| R, Enter | a new game, when one is over; between games any key that has no work of its own (98.1) |
| Esc, F | leave |

The scripted path of the early milestones (`FFS_PATH`) has no key of the game's: a
bench writes the bit. "The arrows flip" exchanges the arrows with Z, slash and M (95.5).
What 1 and 2 choose begins as the options and the machine say (101.3).

The map skips E0 prefixes (SPEC.md 9.7.3), so an enhanced keyboard's grey
arrows read as the keypad's and its fake shifts are not seen at all.

Keys are read once a frame through `OSAPI_KEY_MAP`; a setting changes on a
key's press. (A Shift's press is seen however short it is: section 100.)

### 8.4 The camera

*(Replaced by section 49: the camera is the owner's DEAD ZONE. Nothing below is in the engine.)*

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

The bracket is plain: IRQ0 stays at 18.2 Hz. (In real mode the game has int 09h
while it runs, behind the kernel's handler: section 100.) PIT channel 0 counts down 65,536
a tick (the kernel's mode 2), and `ffe_clk` - Bonanza's `bz_clk_sample` -
counts a reload whenever a sample reads higher than the last, so two samples
must be under a tick (262k clk) apart; it is sampled at every rise.
`ffe_vr` itself spins with no sample in it for `FFE_VRLIM` reads; when they are
up (a slow machine's never are) it samples the clock and goes on, and gives up only
when a refresh has gone since the first such sample. Interrupts are off only from the rise through the first write when
the ball is near the view's top, and on VGA through the palette.

## 9. kern_mega

Kept: no write through CS, no compiled or self-modifying code, no segment
arithmetic (the Hercules image is two claims), far calls through the parts
standard's code selector, segments asked for after the last claim of a
launch. A table's code is put behind the engine, and a constant written into an
instruction (110.1), through the DATA selector.

**What has run there**, under Bochs, on a VGA, last on 2026-12-24 on the build of the first
release (`mega-flipper-*` in `tests/megaport.txt`, five rows, all green): Event Horizon and 640K
launched, linked and played by keys, the parts fetched, and unpacked from what "Reload tables"
keeps by the game's own unpacker (117), damaged files refused, the scores' file written; and
ESCAPEMENT for a whole game, through attract, its score kept and read back. The first runs, a day
before, closed the package for a fault twice, and both are mended: 640K's `FFC_FLIP` chunk is its
last, and the video module copied 3,072 bytes of it past the engine's end (now to the engine's end at
most); and an `OSAPI_SEG` `SEG_SUB` was asked with CX not 0.

**What has not:**

1. The CGA's and the Hercules's modules: Bochs has neither card. With them, a
   65,038-byte claim's last paragraph as a selector's limit (the Hercules's roll frames).
2. A 286 (Bochs's CPU is a 386).
3. A compaction while the window's own claims stand, and the game above 1MB (`tests/megahigh.txt`).
4. The step traces and staged states, attract's and the displays' checks, the help pages, any
   sound card.

In protected mode the Shifts are sampled (27) and not taken off int 09h (100), and the
disk's motor is left alone (117.8).

## 10. Measured

*(The first milestone's. The frame has been measured again and again since: 92.1 and 99 are
the last.)*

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

Of what this once listed only **an EGA's arm of its own** is not built (an EGA plays the
CGA's picture: 97.6): the moon is section 16, the wheel 19, the lamps and moods 16 and
54, the display 15 and 55, the rules 85, sound 14 and 28, the window and its settings 57.

## 12. The physics

### 12.1 The model is the specification

`docs/plans/floppy-flipper/sim/ffsim.py` is the specification and
`apps/flipper/ffphys.inc` its port: one routine a method of `ffsim.Sim`
under the same name with `ffp_` in front, one variable a field with `ffs_`
in front, so a diff against the model reads. The rules are
`apps/flipper/ffrules.inc` (`ffp_rules`): they are inside the model's step, write state
the physics reads and are in the snapshot. (They were a stand-in for a compiled
script, which was decided against: a table's rules are code in its own file, 85.)

- **Formats** are the model's: positions 32-bit signed 16.8 in square units,
  velocities signed 8.8 words, angles 1,024ths of a turn, normals 1.14, a
  product 16 x 16 to 32 signed, scaled down rounded (`r14`, `r16`, `r8`) or
  toward zero (`shr`).
- **The flipper's stroke and range are three routines** and nothing else:
  `ffp_flippers_move`, `ffp_flipper_cap` and `ffp_flipper_power`.
- **A displayed frame is a whole number of steps** (`FFQ_STEPS`, 4 on every
  card; 5 in 640K's Turbo); with the ball at every refresh an
  image is half of them. Each image's steps take the keys read at the
  frame's start. (It was never caught up from a clock; since 99.2 a step may wait an
  image, and a late image is made up for.)

### 12.2 The proof

`python3 tests/flipper/ffe2.py` plays the model's own autoplayer's games
through the model and through the guest and requires **every one of 17
values after every step** to be the same: the model's 16-integer snapshot
and the step count (since the finale, 94, the snapshot is 18, and since 97 the step's
events are compared too). A mismatch is a bug in the port; there is no tolerance.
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

### 12.5 The step made cheap, 2026-12-22 (E3)

*(Section 91 goes on from here: a strike is 14.9k clocks and a wall 8.3k now.)*

Nothing here changes a result: after every change `ffe2.py` matched the model
value for value on all three step rates (the last run 16,000 steps a card;
36,000 and 60,000 earlier in the pass), and it now also reads the engine's
row table back against the model's multiply. Every cut is one of two kinds:
a COARSE TEST that says "the exact lines below would change nothing" and
skips them, or the same arithmetic in registers instead of through memory.
On this machine an instruction with a memory operand is about 30 clocks, and
that - not multiplies - was the step.

| the step, CGA, CPU clocks (mean / 95th / worst) | E2 | E3 |
|---|---|---|
| free flight | 13.5k / 17.1k / 23.0k | **4.7k** / 7.8k / 14.7k |
| a wall, a kicker or a target met | 17.7k / 20.6k / 25.4k | **9.7k** / 14.1k / 19.4k |
| a flipper struck | 27.1k / 34.0k / 34.0k | **23.2k** / 27.1k / 29.1k |
| the ball held | 3.6k | **1.0k** |
| every step | about 13.5k | **4.75k** |

VGA and Hercules are within 10% of those (free flight 5.1k and 5.2k).

What each cut bought, a free-flight step (measured as the cuts went in):

| cut | where | about |
|---|---|---|
| all three flippers at rest and no flipper key down: the stroke is not run; a flipper at rest with its key up is passed over inside it | `ffp_flippers_move` | 1.6k |
| the flippers' boxes as bands of whole units, one band for all three first; outside it the three tests are not called | `.fl1` | 1.9k |
| the pinch test only when something moved the ball after the move found a free cell (`ffp_clean`); the second limit only when something touched the velocity (`ffp_vdirty`) | `.cl` | 1.0k |
| the region's class in one table byte (`ffp_rcl`): the forces', the floor's and the edge's chains of compares are entered only for a region they know | `.f0`, `.over1`, `.ed0` | 0.7k |
| the row of a place by a two-level table (`ffp_rowt`: the multiply's own answer for y >> 9 and where in the low nine bits it steps) - exact, where a table of y >> 8 alone would move walls | `ffp_cxrow`, `FP_MFAST` | 0.25k a lookup |
| the regions' cell from the move's own cell, and nothing at all when it is the cell, or a cell of the region, the ball was in | `.ckq`, `.rq` | 0.9k |
| the move's usual case in registers, with the ball's place written once (`FP_MFAST`), and plain gravity with no drag shift when the speed is under 1 << DRAG_SH | `.f0`, `.mv1` | 1.9k |
| the five cooldowns behind one flag; the rules' four clocks OWED, not counted (`ffrules.inc`), and the rules not entered on a step with no event, no clock due and no flipper key pressed | `ffp_step`, `ffp_rules` | 1.4k |
| the moon's lines as a band | `.moon` | 0.4k |
| a wall: the cell `FP_MFAST` found solid goes straight to the bounce with no second lookup, the bounce reuses the speed into the surface, the leave is `FP_MFAST`'s | `ffp_mhit` | 1.5k a contact |
| a strike: the face's normal only on a hit (and remembered for a still flipper), the limit's loop in registers | `ffp_flipper_hit`, `ffp_limit` | 2k to 4k a strike |

**What is left.** A free-flight step is now: the stroke 0.4k (mean; 0.1k
when no flipper moves), cooldowns and keys 0.3k, forces 1.0k, the move 1.2k,
the flippers' tests 0.9k (mean: nothing above the lower band, 2.7k to 3.4k
for each flipper whose box the ball is in), the moon 0.1k, regions 0.5k, the
rules 0.2k. The targets were 6k, 9k and 14k: free flight is under its
target, a wall is 0.7k over, and **a strike is 9k over and will stay near
there**: it is the model's own arithmetic - 25 signed multiplies a strike
(the ball in the flipper's frame, the taper, the face, the surface's
velocity, the bounce, the grip, the push) - plus three moving flippers'
strokes (2.2k) and the limit's loop. Four strike steps in one frame are the
worst frame the physics makes: 91k to 102k clocks.

Left on the table, result-preserving: the capped stroke rate (`WCAP`)
remembered instead of multiplied each step (0.2k a moving flipper), and the
flipper test's front in registers (perhaps 0.8k of each in-box test).

**Changes to the MODEL that would buy more** (proposals; none is made):

1. *A flipper's test box that fits the flipper.* `FBOX` is 68 units either
   side of the pivot in both axes; a flipper reaches 42 one way. A box per
   flipper of its sweep plus the ball plus one step's travel is about half
   the area, so about half the in-box steps (2.7k to 3.4k each) go. The
   trace changes: the side remembered (`fside`) and the stroke's cap are
   taken at the first step in the box, so a ball arriving mid-stroke is
   capped from a later place. A tuning-sized change, not a different table.
2. *The limit as one scale instead of a loop* (v x cap / m, two multiplies
   and a divide, for up to a dozen passes of v -= v >> 3). About 1k a
   strike. The trace changes: the loop leaves the speed anywhere in the top
   eighth under the cap, the scale leaves it at the cap, so shots are a few
   per cent harder and the cap constants want retuning.
3. *Two steps a frame* halves everything; the table agent's study says it
   plays as a different table without its own tuning. The engine does not
   assume a rate: the constants and the steps a frame are the table file's.

### 12.6 The frame with the cheap step and the flippers drawn, 2026-12-22

`ffe2.py --frames`, the same replay as 12.4 (768 frames a rate), now with the
flippers' poses drawn in it. The model's steps, clocks a frame, mean /
worst: VGA 23.5k / 91k, CGA 23.7k / 102k, Hercules 22.4k / 95k (E2: 52k to
58k / 107k to 113k).

| | VGA, half | VGA, every | CGA, half | CGA, every | Hercules, half | Hercules, every |
|---|---|---|---|---|---|---|
| idle, mean | 70.5k | 50.7k | 105.7k | 81.2k | 113.8k | 99.6k |
| idle, least | 1.7k | 7.7k | 12.6k | 16.2k | 10.1k | 3.3k |
| frames that missed a retrace, of 768 | 6 | 17 | 3 | 9 | 1 | 57 |

The ball at half refresh holds with a frame in a hundred or two late. The
ball at every refresh is close on VGA (a floor) and CGA and not there on
Hercules: what misses is the frame with a strike, a stroke and two
flippers' poses in one image. The "keys" part's one 82k a run is the test
build's own new-game batch, not the game: 751 frames of the game as shipped
have no such span.

## 13. The flippers as sprites (E3)

**The plate has no flipper.** The table's picture is built from
`art/eh-<card>-plate.png`, which `ehart.py` writes with no sprite in it.
`tools/fftable.py` draws nothing: it calls `ehart.py`'s own functions for
the plate (and fails the build if the PNGs are not what they draw now) and
for each of `NPOSE` = 6 poses of every flipper from rest to up, reduced for
each card by `ehart.py`'s own reductions.

**A pose is the plate with the flipper in it, over the flipper's BOX** - the
bounding box of all its poses, in whole bytes and whole card rows. So ONE
copy takes the last pose away and puts the new one down, nothing is drawn
twice and no mask is kept. Only the lines either pose's flipper is on are
moved (a pair of bytes a pose in the `FLIP` chunk): the rest of the box is
plate in both.

| | box, bytes x lines (lower, upper) | a pose | all 18 | kept in |
|---|---|---|---|---|
| VGA | 14 x 42, 12 x 36 addresses | 588, 432 | 9,648 addresses of VRAM | VRAM lines 688 to 808, under the buffers; 38,720 bytes more to load (11.4KB packed) |
| CGA | 14 x 42, 11 x 36 | 588, 396 | 9,432 bytes | the picture's claim, after the picture |
| Hercules | 14 and 15 x 68, 12 x 60 | 952, 1,020, 720 | 16,152 bytes | the picture's second claim, after its half |

No new claim: a Hercules launch already holds the 8 an owner may.

**The engine** works out each flipper's pose every image - round(p x 5 /
swing) - and asks `FFV_POSE` when it is not the pose shown, before the
image is composed. A pose that decides a collision is therefore drawn in the
image its steps were taken for.

**VGA:** the change is OWED and paid by `FFV_BALLW` after the sync, before
the ball's copies, as one latch copy VRAM to VRAM. What the ball's box is
composed over and what its old box is restored from are patched to the new
pose where they meet the owed lines (`ffv_ppatch`), so the flipper and the
ball change in the same refresh and the ball is never drawn over a stale
flipper. A flipper out of the view stays owed until a view shows it.

*(Section 19.3 replaces this paragraph: the picture is left behind, and 90.3 writes only
the bytes that differ.)*

**CGA and Hercules:** the change went INTO THE PICTURE (`ffv_setpose`) - what
the view gains and what the ball's box is refilled from is the picture -
when the view shows the flipper, checked by `FFV_ROWS` before it writes a
row; and its lines in the view are written from the picture to the ring by
`FFV_BALLW` after the sync, before the ball's boxes.

**Measured** (`ffe2.py --poses`: both keys held and let go, both lower
flippers changing in one image; CPU clocks):

| | into the picture, a flipper | to the glass, an image (two flippers) | both, an image: mean / worst |
|---|---|---|---|
| VGA (floor) | - | 15.8k / 20.1k worst | 12.8k / 22.5k |
| CGA | 8.2k | 21.0k / 32.9k worst | 34.2k / 51.6k |
| Hercules | 12.9k | 32.3k / 49.8k worst | 51.6k / 77.5k |

On the 6845 cards half of that is the picture's copy. It could be put off -
the glass written straight from the store, the picture brought up to date
only when the ball's box or an entering row needs those lines - which is
the next cut if these frames must get shorter.

**Checked** (`ffe2.py --played`): the game served and both flippers worked
every 20 images, every finished frame against the plate under the view, each
flipper in the pose the guest reports and the ball's frame at its place. At
half refresh 359 images a card, 161 to 222 of them with a flipper changing
pose: none wrong on any card. At every refresh 1 to 4 of 359 are wrong, each
on a frame that missed its retrace (25 to 47 did, with the flippers worked
this hard). `ffe1.py`'s scripted path is still compared too; its picture
knows the poses.

(E3's claim that `ffe1.py`'s scripted path was compared as well was wrong:
that run never pressed T, so it compared 239 images of an idle game. E4's
does press it - section 18. The path has no key now: the check writes its bit.)

The moon, which E3 left out, is section 16's.

## 14. Sound (E4)

`apps/flipper/ffsnd.inc` is the module (the music agent's port of Bonanza's
`bzsound.inc`; its header is its contract). It makes `OSAPI_*` calls, so it
is INCLUDED BY THE SPINE and runs in the spine's segment.

**Where the data is.** `tools/fftable.py` calls `tools/ffmusic.py`'s own
functions for the bank and every song of its manifest and lays them, each on
a paragraph, AFTER the first collision map in that map's chunk (`COLL` #0):
no claim of their own, because a Hercules launch holds all eight. The inline
chunk `MUSIC` (20, `FFU_*`) says where each is and which song the table plays
(Gravity Well); the spine asks `OSAPI_SEG` `SEG_SUB` for a segment over the
bank and over that song at the launch, so nothing adds to a segment and both
go with the claim. The rider's room was 13,440 bytes (what the map leaves of a
chunk's 64,000 now: 115.2): the table's song first,
the others while they fit; a song that does not fit or is not in the tree
is listed with no paragraphs and named by the build. All three tables' songs fit.

**Events to effects are the table's.** The inline chunk `SFX` (25) is two
bytes an event code: the effect's number in the bank and its priority. It is
built from `apps/flipper/music/sfx.map` (lines of `EVENT effect [priority]`;
no priority takes the effect's own), and 640K's and ESCAPEMENT's from their
`music/sfx.map`. **Nothing sounds inside the model's step**
(Bonanza's rule): after each step that raised events the engine looks each
up and keeps the frame's highest priority (`ffe_sfxev`); `FFE_FRAME` hands it
back with the frame's period (BL, BH, DX:CX), and the spine calls `fs_sfx`
and then `fs_frame` ONCE A FRAME, after the frame's last write to the glass
and before the next frame's steps - never between a sync and the ball.

**What the music does at an event is the table's too** (the stings still
are; WHICH SONG PLAYS is by state since E8 - section 28 replaces the rest of
this paragraph). `sfx.map`'s last
column (the music agent's `INTERFACE.md`) is packed into the `MUSIC` chunk as
two bytes an event: a song to play ONCE over whatever plays (`fs_sting`: a
mode's start and end, a lock, the jackpot, a drain, game over) and a song to
cut to at the next bar - the mode's own theme for `EV_MODE`, the
Singularity's - or "back". The engine keeps the frame's last of each and
hands them back in SI; the spine calls `fs_sting`, then `fs_cut` with
`FSC_BAR | FSC_HOLD` (without the hold when it is already away from the main
song, so the main song stays the held one) or `fs_back`. A ball served goes
back to the main song. A segment over every song is asked of `OSAPI_SEG` at
the launch.

**The device** is `fs_open`'s choice from `OSAPI_SND_CAPS` and `[fs_mode]`:
the AdLib where SOUND.DRV publishes one, else the speaker. In the game **N**
steps AdLib/speaker (automatic) -> speaker -> off, and **U** turns the music
off and on (effects stay). `fs_close` runs on every way out of the bracket.

**Measured in the real frame** (the spine's marks round `fs_sfx` and
`fs_frame`; 336 frames of a served ball, clocks a frame, mean / 95th /
worst): the speaker on the CGA machine 5.3k / 13.3k / 15.9k; the AdLib on
the Hercules machine with a Sound Blaster 10.8k / 23.6k / 29.6k.

In the replayed frame of 12.6 with the speaker playing (768 frames a rate):
the sound 4.5k to 5.9k a frame mean, 14.9k to 17.9k worst; idle at half
refresh, mean / least: VGA 66.6k / 9.8k, CGA 99.9k / 14.5k, Hercules 107.3k
/ 4.6k; frames that missed a retrace at half refresh 7, 5 and 1 of 768 (at
every refresh 36, 11 and 88). The model's trace still matches.

**Room.** (E4's: the head was 12,114 of the engine's 12,288 bytes, and the manifest did
not fit the rider's room whole. 62 and 85.3 have the head since; the songs all fit.)

## 15. The display (E4)

`apps/flipper/ffdmd.inc` is the module (the display agent's; its header is
its contract, `docs/reports/FLIPPER-PROBE-P6-2026-12-22.md` its measurement).
It calls no kernel slot and wants DS = the segment it is assembled in, so it
is INCLUDED BY EACH VIDEO MODULE with that card's writer, through
`apps/flipper/ffvdisp.inc` - the part every card shares, one copy.

**Verbs.** `FFV_DTEXT` (a line of ten characters onto the text layer, only
the pairs that changed), `FFV_DCLIP` (start a clip, stop it, or the next way
of writing lines), `FFV_DSHOW` (once a frame, after `FFV_ROWS`: a clip's next
frame when due, then dirty rows to a budget).

**Two glass displays, one canvas.** The table has an upper and a lower
display (`FFP_DISP`); both show the same canvas. *(Section 55: both are kept
current now. This is what it was:)* only the one the view shows is written.
When the view comes to the other it is pointed at and every row made dirty,
and the budget spreads the repaint over frames.

- **VGA:** rows go straight into VRAM at the display's world address, in DAC
  entries 80, 85, 90 and 95 (the plate's palette has them). **The ball over a
  display:** a display row may not be written through the ball's pixels or
  through the box saved under it, so while the ball ON THE GLASS lies over
  the display in view, the display writes nothing and its rows stay dirty; it
  catches up when the ball has passed. Clips never meet this: they run only
  while no ball is drawn.
- **CGA and Hercules:** rows go INTO THE PICTURE - so a row the view gains and
  the ball's box are both made from the display as it is - and each row
  written is owed to the glass like a flipper's lines (section 13): paid by
  `FFV_BALLW` after the sync, before the ball's boxes, and a ball lying still
  over a row that changed is composed again. Nothing is written straight to
  the ring, so the Hercules's bank addresses are the ring writer's alone.
- The CGA's and the Hercules's plates still carry the preview's score in
  their displays; `tools/fftable.py` darkens the dots' rectangles, because
  the module writes only the lines its mode uses, over a ground it takes to
  be black.

**The clips** are `tools/ffdmd.py`'s blob of the seven under
`docs/plans/floppy-flipper/clips/` (27,689 bytes), chunk `SCENES` #1, in a
claim of its own on VGA and CGA. A Hercules launch has no claim left: the
same chunk is read behind its picture's second band (section 56; until then
a second copy of it rode the first band, without `tilt`).

**What it shows** (the engine's `ffe_display`; the words are chunk `SCENES`
#0, `FFW_*`). E8 gave it lines of sixteen and the page's own words: section 29
replaces the three text lines below, and section 30 says when a clip starts.

- line 0, the score, in figures with commas;
- lines 1 and 2, an event's message for three seconds, else the OBJECTIVE -
  `sim/RULES.md`'s table, first row that applies, as `sim/ffui.js` has it:
  game over, the bonus, tilt, the plunge, a mode and its seconds left, a lit
  lock, the open hole, the skill shot, the ramp;
- a clip, when an event has one: the wormhole's transit `wormhole`, a hole
  capture `blackhol`, a lock `lock`, the Singularity `singular`, a ball
  served `launch`, tilt `tilt`. **A clip starts only while no ball moves -
  held, or at rest in the plunger lane - and is stopped the frame one does**:
  a clip frame's decode is 3k to 18k clocks and is not budgeted by anything.
  (`jackpot` had no event then; it is `EV_JACKPOT`'s since section 28. When a clip starts
  and stops is section 43's.)

The display's lines were TEN characters (the module's font was 5 x 7 on a
pitch of 6). The objectives were `ffui.js`'s `big` pairs as they are; its
messages are written for sixteen columns of a 3 x 5 font the module had not
got, so each was re-fitted to ten by hand in `tools/fftable.py`. (Section 29 has the
lines of sixteen.)

Each of the three lines is sent only when its signature - which text, and
its figures - changes, and the module then draws only the pairs of
characters that differ.

**The budget is read off the clock, not guessed.** Each frame, after the
steps, the poses and the rows the view gains, the engine takes what the
frame has left: two refreshes, less the time since the last present, less
the card's RESERVE for what is still to come (`FFP_DRES`: compose, the flip
and rows after the sync, the palette, the ball's write and the sound, each
at its measured 95th centile - 17,500, 14,000 and 18,000 PIT counts on VGA,
CGA and Hercules), less `FFP_DPOSE` more in a frame a flipper changes pose
in. What remains, in units of 256 clocks (a unit of `fd_write` measures 86
to 218) - 512 on the Hercules, where a dot row's lines to the ring cost
about as much again (`FFP_DSHIFT`) - capped at the whole display, is
`fd_write`'s budget; nothing left
is a budget of nothing. So a frame with the ball held gives the display
nearly all of itself, a quiet frame of play a few rows, and a frame with a
strike none.

**Lines.** Every-other-line is the default on every card (`FFP_DMODE`) -
on the VGA too since 2026-12-23, the owner's choice ("it looks/feels like
a purposeful design choice (for a display) instead of like a performance
one"); **L** steps through the card's ways and the window's "Every line"
is still there. A change of way darkens both displays first. What it did
on the VGA (`ffe2.py --frames`, half refresh, 768 frames, clocks a frame,
mean / 95th / worst; floors): the display's part 10,439 / 55,800 / 74,158
-> 9,693 / 48,958 / 64,060; the displays' late pass 3,614 / 27,335 /
66,630 -> 3,492 / 25,552 / 58,060; late frames 5 -> 5. `ffe1.py` 0 wrong
and `ffe9.py` holds with it (they read the way off the guest).

## 16. Props (E4, E5): the things that move and light

**A prop is a sprite like a flipper** (section 13): a box and its poses, each
pose the plate with the prop in it, one copy a change. The `FLIP` chunk lists
every sprite of a card - the flippers, then the props, top to bottom
(`FFJ_NSPR`; Event Horizon's room is 72, a small card's of another table 104) - and for
each what moves it (`FFJ_DRV`, six bytes) and how soon a change must show
(`FFJD_CLASS`, section 19). This is Event Horizon's; 640K's props are 81's,
ESCAPEMENT's 114's:

| driver | pose |
|---|---|
| `FFJK_FLIP` | the model's angle (section 13) |
| `FFJK_EVENT` | 1 for some frames after an event (any argument, or one), else 0 |
| `FFJK_LAMP` | lamp `FFJD_A`'s answer, 16.2 |
| `FFJK_SPIN` | a spinner: the quarter `spin_a` has turned to; a blur while `spin_v` is over `SPIN_UNIT / 8` a step |
| `FFJK_PLUNGE` | the pull, nine poses, and its way back after a launch (58.3) |
| `FFJK_MOON` | the moon at one of its eight places: away; here; hit, for some frames after `EV_MOON` |
| `FFJK_HOLE` | the hole's ring: open while the hole is lit, blinking while a lock is |
| `FFJK_SCOOP`, `FFJK_MOOD` | an orbit foot's scoop; the table's mood, which is no box (32) |
| `FFJK_LOCK` | a locked probe beside the hole (62) |
| `FFJK_DISK` | the disk, where no palette turns it, while the Singularity runs (94.4) |

### 16.1 What each card shows

| prop | VGA | CGA, Hercules |
|---|---|---|
| two slingshots, the kickback's chevron, two spinners, the plunger, the hole's ring | poses | poses |
| the moon at eight places | poses: the one sprite of the export laid over the plate at each place (`tools/fftable.py moon_vga`) | poses |
| 44 lamps | two palette entries each (`FFJF_W` = 0) | poses; a bumper's lamp is its cap |

The two scoop ends (the export's AMBIENT pair - the model raises no event
for them) are shown on the CGA and the Hercules since E8: section 32. The export's boxes are cut to what a pose changes, whole
bytes across.

### 16.2 The lamps are the page's

A lamp's pose is `sim/ffui.js lampStates`, ported (`ffeng.asm ffe_lamps`; the
lamps' numbers are that function's): the state it stands for, a flash for an
event's steps (`FFJ_FL`: bumper, stand-up, inlane, outlane - the page's steps
scaled to the card's rate), and **the wanted shot blinking three times a
second**: the lamps of the objective (`ffe_objective`, RULES.md's table), on
and off for `FFJ_BLINK` steps of the model's clock - a count of steps, so the
rate is the same at any frame rate.

### 16.3 The records' rules, and two boxes that meet

The export's `light` rules were corrected (the table's eighth pass) to the
page's `lampStates` and `objective`, which is what `ffe_lamps` carries in
code. They are READ as a guard: `tools/fftable.py prop_list` holds the rule
the engine implements for each lamp number and stops the build when a record
says anything else; a flash's length (the lanes') is taken from the record.
Nothing is overridden any more. The hole's ring follows its record too:
blinking while a lock is lit, else open while the hole is.

Every plate shows every lamp off, and a prop's pose 0 IS the plate (the tool
refuses one that is not), so a launch copies only the flippers into the
picture. With the boxes cut to what a pose changes, no prop's box meets a
flipper's on any card; the moon's places still meet one another. `FFJ_PAIR`
lists such pairs; the video module puts back what a write may have covered
(`ff6845.inc ffv_remark`: the higher sprite on top, pose 0 under everything;
the VGA writes pose 0 first) and such a sprite is never the wheel's. The
tool still cuts a lamp's box back if a held flipper ever lies in it.

**Another lamp's pixels are cut out of a lamp's strip** (CGA, Hercules):
section 68.2.

### 16.4 Memory

*(E5's figures. 31, 58.3 and 62 have the store since.)*

VGA: after the table's 600 lines VRAM has 219 more. 72 hold the compose
buffer and the save areas, which are 16 addresses wide; the 147 from line 672
are the linear pose store, and the flippers alone are 121 of them. So props
are kept BESIDE the compose buffer where they fit - a column each, pose under
pose, `FFJF_AT` below 0 (`tools/fftable.py vga_side`) - in the 64 addresses
by 72 lines nobody else used, and the rest go in the store. CGA: the poses
are 17,485 bytes, a claim of their own (the eighth; a second `ART` band that
holds no line). Hercules: 28.8KB after the picture's second band, 64,254 of
the chunk's 64,256 bytes - FULL: the next prop there needs the flippers'
poses stored by their own rows.

## 17. The start-up speed test (E4)

*(Replaced by section 101: the window runs a test of its own, the line is measured and one a card,
and the player can say no. `ffe_speed` is gone from the engine.)*

`ffe_speed`, in `FFE_INIT`: 64 rounds of a piece of the strike's own
arithmetic (a direction, its normal, two signed multiplies, a rounding),
timed on the PIT, the least of three runs. A 4.77 MHz 8088 takes 20,357
counts (MartyPC, measured). **The ball is drawn every refresh only on a
machine that takes 11,300 or fewer - 1.8 times that speed**; keys 1 and 2
still force either rate.

Where 1.8 comes from: at every refresh an image has one refresh, and the
worst image measured on the 4.77 MHz machine - a strike's two steps, two
flippers' change of pose, the compose and the sound - is about 115k to 130k
clocks on the CGA (a refresh is 79.6k) and 114k on the VGA at its floor
(68.1k): 1.5 to 1.7 times too long. The Hercules's is about 200k against
93.9k: it wants 2.1. An 8 MHz 8086 is 1.68 times the clock and a 16-bit bus:
it should measure about 9,000 to 10,000. **Predicted, not measured**: no
machine here is faster than the 4.77 MHz 8088, so the threshold has been
exercised only on the side that says no.

## 18. Measured with everything on (E4, 2026-12-22)

Sound (the speaker), the display, the props, the music's cuts and the speed
test in the build; MartyPC; VGA figures are floors.

**The model's trace** still matches value for value: 6,000 steps a card
after the last change to the engine.

**The scripted path** (`ffe1.py`, which pressed T then; the displays' dots are
not judged there, they hold what the game last wrote): 239 images a rate a
card and 239 more with the fine scroll on the CGA and the Hercules - 1,912
images, none wrong. Loads: VGA 19.5 s (10 reads), CGA 12.0 s, Hercules 14.5 s.

**The replayed session** (`ffe2.py --frames`, 768 frames at half refresh, an
autoplayed game with captures, clips, messages and every prop):

| clocks a frame | VGA | CGA | Hercules |
|---|---|---|---|
| the model's steps, mean / worst | 23.5k / 90.2k | 23.7k / 105.2k | 22.4k / 92.6k |
| the display, mean / 95th / worst | 6.8k / 19.8k / 43.1k | 5.7k / 20.8k / 44.9k | 6.8k / 21.5k / 39.9k |
| the sound (effects, cuts, sequencer), mean / worst | 4.7k / 15.6k | 4.6k / 17.8k | 6.1k / 18.7k |
| idle, mean / least | 59.1k / 6.3k | 86.4k / 7.5k | 89.9k / 2.2k |
| frames that missed a retrace, of 768 | 10 or 11 (four runs) | 5 | 8 or 10 (three runs) |

So half refresh holds at ABOUT 1% with everything on, and on two cards a
little over it: 1.3% to 1.4% on the VGA (a floor), 0.65% on the CGA, 1.0% to
1.3% on the Hercules. **What takes it over is not what E4 added.** The late
frames, part by part (`ffe2.py --frames` lists them): every one on the VGA
is a frame with the model's steps at 61k to 91k - three or four STRIKE steps
- with a compose of 27k to 37k and a ball write of 13k to 17k (the ball over
a flipper changing pose), and the display at 2k to 3k: its budget had
correctly given it nothing. Raising the VGA's reserve from 15,000 to 17,500
counts changed nothing (11, 11, 10). E4's sound, 2k to 12k in those frames,
is what tipped frames that were at the edge before it: E3 measured 6 of 768.
The cure is the strike (12.5's proposals, the model's to take) and the
VGA's compose, which are the next work; nothing was cut from E4 to hide it.
The ball at every refresh does not hold on this machine with everything on
(28 to 203 of 768); section 17's test keeps it at half.

**The played game against the picture** (`ffe2.py --played`: the ball served,
both flippers worked every 20 images; each finished frame against the plate
under the view, every sprite in the pose the guest reports, the ball, and -
when a display is in view with no row waiting - the display as the host
renders the module's own canvas). At half refresh, 359 images a card: none
wrong on any card, with 271, 191 and 216 of them judging a display too and 7
to 9 props seen struck or up. (On the VGA a display row reaches the glass
before the sync the ball waits for, so there a display is judged only
across frames it did not change in.) Working both flippers that hard is the
worst case for the retrace: 3, 15 and 26 of 359 frames late on CGA, VGA and
Hercules - a flipper's change of pose on the Hercules is 26k clocks each.

**Seen once, not explained:** one of five Hercules replays did not take a
key (2, for every refresh) pressed right after the replay ended; the same
run repeated took it. The harness holds the key for 8 refreshes.


## 19. The wheel (E5)

Bounce Bonanza's wheel (`apps/bonanza/bzwheel.inc`), ported: a prop's change
is DUE, its class says how long it may wait, and until then the engine
commits it in the time the frame would spend spinning for its sync.

### 19.1 Classes

| class | on the glass | who |
|---|---|---|
| MUST | the image it happens in: `FFV_POSE`, written after the sync with the ball's box | flippers, drop targets, a VGA lamp (the palette's window is its wheel, section 16) |
| FAST | the next image at the latest | slings, bumpers, spinners, the plunger, the kickback |
| SLOW | within `FFW_PRO` (2) images, `FFW_PROMAX` (3) promoted an image | lamps, the moon, the hole's ring |
| AMBIENT | within 4 | the two scoops, on the CGA and the Hercules (32); 640K's fan |

A sprite outside the view is told at once and costs flags: the video module
keeps the pose as state, and its picture catches up before its rows show.

### 19.2 What is ported, routine by ancestor

| ours | ancestor | the ancestor's figure | ours, measured |
|---|---|---|---|
| `ffe_props` - the quiet walk, the true pose off the step clock | `bz_props`, `bz_ltrue` | 4,735 clocks a frame before the quiet walk, 1.8-2.6k after | poses and props together 2.5k a frame mean, 4.8k 95th, on every card; a full walk (state changed) 15k - put off in a long frame (19.4) |
| `ffe_queue` - candidates, promotion | `bz_props`' choice, `bz_wpro` | promoted after `BZ_WPRO` frames | by class, above |
| `ffe_wheel` - the deadline test, AHEAD and BEHIND of the beam, the spin, the trim | `bz_wheel`, `bz_wreck`, `bz_wahead`, `bz_wbehind`, `bz_wcommit` | margin 1600 counts, guard 2 lines, trim -12 / +1 | margin 1600, guard 2; 61 commits in 768 frames on the CGA, 18 on the Hercules, none past the deadline |
| `ffe_wcalib` - the commit's own path timed at start-up | `bz_wcalib`, `bz_wspan` | CGA 290 / 2,248 / 891 counts | 8x16, 24x16, 24x8 bytes: CGA 1386 / 3403 / 2538, Hercules 1378 / 3330 / 2407, VGA 952 / 2320 / 1457 (floor) |
| `ffv_wlines` - the commit's loop | `bz_wprect` | 8.9k clocks a 3x3 rotor, CGA | fixed 538 counts, 54 a line, 4.4 a byte (CGA); a lamp of 4 bytes by 13 lines 1.5k counts |

Changed from the ancestor: the beam is reckoned from the last present's rise
and the card's line time (`FFK_B0`, `FFK_LINE`), because at half refresh the
sync is two rises on; a candidate's cost is its whole box by the calibration;
the trim widens the margin instead of scaling every cost; the quiet test is a
hash of the state words a pose reads. Not ported: the lead (a commit carried
across the sync), the clock group.

### 19.3 The picture is left behind (CGA, Hercules)

*(Section 90: it is brought up to date in a frame's slack too, and the list's walk is two compares an entry.)*

A change goes to the glass straight from the pose store; the RAM picture is
brought up to date only where something reads it - the ball's box
(`FFV_BALLC`) or rows the view gains (`FFV_ROWS`) - by `ffv_fresh`. The
sprites owed to the glass and those the picture is behind for are LISTS: a
walk of sixty sprites in each of three verbs was 6k clocks an image.

### 19.4 A long frame

When more than a refresh has gone since the sync at the walk, and the drop
bank is as it was, the full walk waits an image. The wheel does not run in
an image whose view moved more than the ring's slack.

### 19.5 Measured, 2026-12-22 (MartyPC; half refresh, everything on, 768 frames)

| card | missed | of the frame: mean idle | the wheel |
|---|---|---|---|
| VGA (floor) | 11 (1.4%) | 56.1k | 0 commits (its lamps are the palette's) |
| CGA | 6 (0.8%) | 83.3k | 61 commits, 0 late |
| Hercules | 1 (0.1%) | 108.8k | 18 commits, 0 late |

The played check (flippers every 20 images, every finished frame against the
picture): 0 wrong at half refresh on all three. A prop may show as the NEXT
image has it, a refresh early - that is the wheel - and the check allows it.
At every refresh, which is not what ships, one CGA image in 299 showed a
flipper at the view's top a refresh late (its write follows the beam there).

What the VGA's late frames are made of: the model's steps in a strike (36-49k,
87k in the worst), the off-glass compose (23-31k) and the ball's write with
the pose copies (16-30k). Not done: the capped stroke remembered, the flipper
test's front in registers, the compose and the pose copy sharing work.

## 20. Loading (E6)

*(Section 93 is how a launch loads now, and its times.)*

**Where the time goes** (MartyPC, a 360KB floppy; the VGA's figures are floors):

| | VGA | CGA | Hercules |
|---|---|---|---|
| launch to the first frame | 19.8 s | 13.1 s | 16.0 s |
| the table's reads (`OSAPI_FILE_READ_SEQ`) | 13.6 s | 7.4 s | 9.1 s |
| unpacking (LZ4) | 3.9 s | 1.7 s | 2.1 s |
| the rest: the package's parts off the disk, the ball's frames shifted, set-up | 2.3 s | 4.0 s | 4.8 s |
| int 13h calls / sectors (parts included) | 32 / 363 | 18 / 218 | - |

The disk is the floor: the controller's own transfer is 5.9 s of the VGA's
13.6 (181KB at a 360KB drive's rate) and the rest is about 0.22 s a call. A
read ends at a cylinder (18 sectors), so the fewest calls is sectors / 18 -
21 for the VGA against 32: merging a chunk's read with the next one's would
take about 2 s off the VGA and 1 s off the others, and wants two chunks in
one buffer. (Done: 93.2.) The ball's frames shifted at load were 1.8 s on the CGA (0.48
since 93.3); stored shifted they are four times the bytes to read, which is no gain.

**What the player sees.** In the window, "Loading the table..." and a bar that
grows as each read comes back - by the clusters read of those this card
reads on the desktop, summed off the directory (`flipper.asm ff_ptotal`,
`ff_prog`: each read draws only the part of the bar it adds). On the VGA the
picture's bands arrive inside the bracket, and there the table is its own
bar: each band is shown as it lands (`FFV_PEEK`), its last line at the
glass's foot, so the table comes down the screen and the fourth band leaves
the view the game starts on. The OS's busy pointer (`OSAPI_CUR_BUSY`) is for a
hold of the graphics lock and a launch holds none.

## 21. The pause, and leaving (E6)

P sets `FFS_STILL`: no step of the model is taken, so its clock - and every
clock read off it: the rules', the blink, a flash - stands and goes on
without a lurch (measured: 72 steps in the 0.58 s after P on the CGA, at 120
a second). The frame goes on: the keys are read, the palette's cycles turn,
the display says PAUSED / P RESUMES. `FFE_FRAME` answers `FFX_PAUSE` and
`FFX_RESUME` on the two presses and the spine calls `fs_pause` and
`fs_resume` (ffsnd.inc: silent at once, on from the same row). N under the
pause opens the next device silent (`[ff_paused]`), and P then starts its
song. A flipper held across the pause is still held after it.

Esc or F leaves from any state - a pause, the middle of a clip - through the
one way out: `fs_close`, `FFV_DONE`, the bracket's return (the kernel puts
back the desktop, the mode and the clock, SPEC.md 53). **Alt+Enter**: no XT
BIOS delivers it (SPEC.md 9.7.1), so an app that wants it reads the key map;
the engine does, and it leaves the bracket for the window, as Esc does.

`tests/flipper/ffe6.py` checks each of these by state.

## 22. The keys (E6)

The engine's keys are `OSAPI_KEY_MAP` (SPEC.md 9.7.3), asked once a frame: the
keys HELD at that instant. So a key pressed and let go between two frames
was never in the map - a flipper that did not flip - and a long frame makes
the gap longer. Two things follow:

- **A typed key cannot be lost.** The spine drains the BIOS's buffer every
  frame (it must, or it fills and beeps) and sets each typed key's scancode
  in that frame's copy of the map: one frame of the key, whenever it was
  pressed. Z, /, Space, P and every toggle are typed keys.
- **A Shift types nothing**, so a Shift tap shorter than a frame can be lost.

Measured (`ffe6.py`, 60 taps a row at random phases over 4,129 frames of a
played CGA game):

| held | 4 ms | 12 ms | 30 ms | 60 ms | 120 ms |
|---|---|---|---|---|---|
| Z, / | 59 of 60 | 59 | 60 | 60 | 60 |
| a Shift | 8 | 20 | 55 | 60 | 60 |

(The two typed taps not counted fell a frame after another tap of the same
key: one press to the model, which is what two taps 50 ms apart are.) Both
flippers and the plunger held at once all read (the map is a bit a key; what
a real XT keyboard's matrix passes is the keyboard's). (The Shift's gap was half closed
by section 27, the map sampled in the frame's waits, and wholly by section 100, int 09h
while the game runs.)

## 23. Memory (E6)

*(E6's figures. Section 77 has a launch's claims by table, 93.6 a launch at its most,
92.9 and 117.5 what is free in play.)*

**Claims at the first frame** (kern_big, a 640KB machine; bytes; an owner may
hold 8, SPEC.md 50):

| claim | VGA | CGA | Hercules |
|---|---|---|---|
| the carve: spine, engine, the table's head | 42,496 | 42,496 | 42,496 |
| the video module | 13,312 | 13,312 | 14,848 |
| collision map 0, with the sound's bank and songs | 61,440 | 61,440 | 61,440 |
| collision map 1, with the regions | 61,440 | 61,440 | 61,440 |
| the ball's frames | 31,232 | 58,880 | 65,536 + 30,208 |
| the picture | (VRAM) | 49,152 | 64,000 (with the clips) + 65,536 (with the poses) |
| the poses | (VRAM) | 18,944 | (in the picture's second) |
| the clips | 29,184 | 29,184 | (in the picture's first) |
| the VGA's band buffer (could go back after the upload) | 49,152 | | |
| claims / bytes | 7 / 288,256 | 8 / 334,848 | 8 / 405,504 |
| free in the arena after | 185KB | 156KB | 93KB |

(The Hercules's column changed in E8: section 31 has the pose store in the
ball's second claim. And again in E13, section 56: the picture is 40,064 and
64,272 bytes - the second with the clips - and the raw ball frames are read
into the second's own place instead of a claim of their own.)

**Free inside them.** The two maps' claims have 1.4KB each. The Hercules's
picture claims are full: 46 bytes in the second, 1.7KB in the first. **The
next Hercules byte goes in the ball's second claim**: it is 30KB of a
possible 64KB, so 34KB can ride it - the pose store whole (29KB), as the
sound rides map 0 - which empties the picture's second claim of 29KB for
the scoops, the moods and the next table's props. That move is not made yet
(a rider's chunk read into a sub-segment of the ball's claim, and the store's
segment told to the module apart from the picture's). After it, the next
thing is the flippers' poses stored by their own rows (4.8KB back).
The CGA and the VGA have no claim left over either (8 and 7 of 8), but the
CGA's pose claim can grow to 64KB (45KB more) and the VGA's VRAM has 11
lines of the store and 1,100 addresses beside the compose buffer.

**The pre-check.** Before the disk is touched a launch asks what the heap
can deliver (`MEMP_AVAIL`'s total: every claim is under 64KB) and refuses
when it is under what its card claims at its most, saying both: "Needs 386K of free
memory: has 212K." The figure was a constant a card (`FF_NEEDKB_*`: 252, 310 and 386KB
then); it is the table's own now, `FFT_NEED` in its file (77, 60.9), and what the window
holds that a launch may have counts as free (`ff_memory`: 85.6, 93.4).

## 24. The worst frame (E7, 2026-12-22)

*(The late frames as they are now: 92.1, and on a flip 99.3.)*

Half refresh with everything on missed 10 of 768 replayed frames on the VGA
(section 19.5), and every late frame there was a flipper's strike. What a
strike's frame was made of, measured part by part (`ffe2.py --frames` and the
marks; VGA, clocks): the model's steps 85-91k, **37k more in the same span
that was not the model**, the compose 27-34k, the ball's write with the pose
copies 13-18k, the sound 2-12k. A frame is 136k.

**What was cut, none of it a result** (the trace is section 12.2's, run after
the last change: 30,000 steps a card, every value the same):

| cut | where | a strike's frame |
|---|---|---|
| An event's code says what it can reach (`ffe_evc`, built by `FFE_INIT` from the same records): a code that strikes no prop and flashes no lamp walks neither list. A flipper's strike is an event a step, and each walked sixty props | `ffe_sfxev` | **27k** (four events) |
| Two boxes of the ball that do not MEET are written apart: the union is copied twice and a fast ball's is ten times a box. Apart, no address is written twice either | `ffv_v_ballc` (and `ff6845.inc`'s `.w2`) | up to 12k of the compose and 6k of the write, in an image the ball crossed |
| The test's front in registers: from the box test to "no hit" nothing is read back from memory | `ffp_flipper_hit` | 0.7k an in-box test |
| The response in registers: the normal in BP and DI, each product scaled where it is made | `ffp_flipper_hit.hit`, `.rel` | 0.9k a strike |
| The capped stroke's rate worked out where the cap is set, not multiplied every step | `ffp_flipper_cap`, `ffp_flippers_move` | 0.3k a step of a capped stroke |
| A sprite's whole box against the ball's box before its owed lines are worked out (three multiplies each, for the two flippers the ball is not on) | `ffv_ppatch` | 1k to 2k |

A step with a flipper struck is now **21.1k clocks on the VGA and 21.5k on
the CGA** (mean; 22.9k and 23.2k before), free flight 4.9k and 4.6k.

**A LONG IMAGE** (`ffe_long`, set by `ffe_play`): the model's steps ended more
than a refresh after the last present (half a refresh at every refresh) -
three or four strikes. What can wait an image waits:

- the pole's turn (twelve multiplies, 4k): the next image turned it by the travel of
  both (since 92.2 it is `ffe_turn`, and that image's turn is not made up);
- the palette's cycles (`FFV_PAL` with AH = 2: the lamps' colours still go);
- the props' walk, when the drop bank is as it was (`ffe_props`);

  *(Section 54: the cycles wait one image and no more; the walk three at
  most, and the blink in it none.)*
- on the VGA, the display's look for a line to write (3k). On the ring cards
  the display is also what points at the display the view gains, so there it
  is still called.

*(Section 49: the Hercules's top speed is 7 rows an image now.)*

**The Hercules's chase is 8 rows an image, not 9** (`tools/fftable.py`,
`speed1`: 32 lines; the hardest flip climbs 30). Nine rows were 72k to 95k
clocks before one wait, and once section 26's fix made the picture catch up
for sprites told while out of the view, those images missed.

**Measured** (`ffe2.py --frames`, half refresh, everything on, 768 frames,
three runs a card; MartyPC; the VGA's figures are floors):

| | before (19.5, and E6's run) | now | of the frame |
|---|---|---|---|
| VGA | 10 or 11 | **6, 6, 5** (5, 5, 6 before the sampler's last placing) | 0.65% to 0.78% |
| CGA | 1 to 6 | **5** (4, 5, 6) | 0.5% to 0.78% |
| Hercules | 1 to 10 | **5, 7** (5, 4, 3) | 0.4% to 0.9% |

One or two of a run can be the TEST build's own: its new-game batch (a frame
whose "keys" part is 82k) and the first image after a script's hold, whose
wait is reckoned from a present that is seconds old. The shipped engine has
neither. The model's steps in the worst frame: 81k to 86k (91k).
Path less physics, a strike's frame: 37k then, 7k to 12k now.

**What the late frames still are.** On the VGA, four strike steps (71-81k)
with a compose of 28-30k and a write of 13-18k: 140k to 150k of work in a
136k frame. Under 1% but **not by much, and the VGA's figures are floors**:
with ISA wait states its compose and its copies are dearer. What would buy
real margin, in order: the model's `FBOX_FIT` (section 25: 0.9k a strike
step, 0.45k every step); the ball's planes as a stream the copy reads (10k of
every compose is 52 runs at 100 clocks of overhead each - a `BALL` chunk
format change); a flipper's pose stored by its own columns (the two lower
flippers' copies are 8-10k of a strike's write); the face's normal from a
table by pose (0.7k a strike step, 4KB); and the model's own "one strike a
frame". Every 1k clocks added to every frame is about 0.1% more of them late
(measured while the key sampler was being placed, section 27).

## 25. FBOX_FIT is ported (E7)

The model's switch `FBOX_FIT` (a test box per flipper that fits its sweep,
`FBOX_PAD` round it: `Sim.__init__`) is carried: `ffp_setup` builds each
flipper's box into `ffp_fbox` (x lo, x hi, y lo, y hi from the pivot) - FBOX
either side with the switch 0, the model's own loop over the poses with it 1
- and the bands of whole units and `ffp_flipper_hit`'s exact test read those
four words. The engine follows the table file's constant; `tools/fftable.py`
no longer refuses a table built with it on (it still refuses `CAP_SCALE`).

**With the switch ON on both sides** (the model's file changed for the run
and put back): **60,000 steps a card on all three cards, every one of the 17
values the same after every step** - 180,000 steps, 28 to 35 kinds of event.

**What it saves** (`ffe2.py --cost`, 4,096 steps, clocks, switch off then on):

| | CGA | VGA |
|---|---|---|
| every step, mean | 4,683 -> 4,466 | 5,037 -> 4,610 |
| free flight | 4,621 -> 4,384 | 4,941 -> 4,490 |
| the three flippers' tests, a free-flight step | 791 -> 537 | 1,180 -> 710 |
| a flipper struck | 21.5k -> 21.1k | 21.1k -> 20.1k |

The frame table with it on was 5, 4 and 7 late of 768 (VGA, CGA, Hercules;
one run each, before section 27): no fewer, because the worst frames have the
ball in the struck flipper's box either way.

**The model turned it on the same day** (`sim/CHANGES.md`): a full run of
the model's checks with it on moved no figure, so the shipped table carries
`FBOX_FIT` = 1 and the costs above with it on are the shipped ones.

## 26. A pose told to nobody, and what a late frame shows (E7)

**`ffe_due` called `FFV_POSE` for sprite 11,123.** For a sprite out of the
view it went to `.set` with BX as `ffe_inview` left it - the table's
`FFC_DESC` - where a sprite's index was wanted. So the sprite itself was
never told (its lamp or prop stayed as it was until something else asked),
the engine wrote a word 22KB past `ffe_pose`, and the video module wrote a
byte or two 11KB past its own arrays - on every card, into whatever claim
lay there. Found because the write landed in the test build's log after an
unrelated change moved it. Fixed (`jnc .set2`); the picture now catches up
for such sprites when their rows come into view, which is work the engine
was skipping by accident (the Hercules's chase, section 24).

**The played check at every refresh** (`ffe2.py --played`; not the shipped
rate). VGA, 1,199 and 719 images: every mismatch is an image that RAN LATE -
the one just presented with its writes after the sync (the ball's box, a
pose's copy) not yet on the glass, for one refresh. The column 68 pixels wide
that E6 saw twice did not come back in those 1,918 images, nor in 1,199 of
E6's own build; it is not explained beyond that. Two orders are changed in
the VGA module, both contained:

- **the ball's copies go before the flippers' when they are wholly above
  every due sprite's box** (`ffv_v_ballw`, `ffv_pmin`): they meet none of it,
  so the order changes no pixel, and the beam is met by the upper thing
  first. Two flippers' copies are 10k to 20k clocks and the beam is on the
  view's line 30 by then;
- **a sprite due within `FFV_TOPG` lines of the view's top leads the beam as
  a box there does** (`FFR_ROW0`: `FFV_BALLW` first, interrupts off, the
  palette at the next window).

*(Section 54: there is no next window in a played game. The palette now
follows the box in the same window, and in such an image part of it is
written with the beam in the picture.)*

The palette is written only in the window after a rise (the mid rise, or the
present's), with interrupts off: no path writes it mid-scan. At half refresh
the check is clean on all three cards (479 images a card after the last
change, flippers worked every 20 images: 0 wrong). At every refresh one image
in 479 was still wrong on the VGA and one on the CGA - a flipper's pose or
the ball at the view's top in a frame that ran late.

## 27. The Shifts sampled (E7)

*(Protected mode's alone since section 100: in real mode the game has int 09h, and no tap is lost.)*

A Shift types nothing, so the map at the frame's start was all a Shift tap
had (section 22: 8 of 60 at 4 ms, 20 at 12 ms). No kernel change, and no FSX
rate hook can do it: a hook may call nothing in the kernel (SPEC.md 53.2.2)
and `OSAPI_KEY_MAP` is a copy by design (SPEC.md 9.7.3), not a pointer.

**So the engine's waits sample.** The link block carries a far pointer to the
spine's `ff_ksamp` (`FFL_KCB`, `FFL_SCS`, `FFL_SDS`): one `OSAPI_KEY_MAP`
into the spine's own 16 bytes, the two Shifts OR-ed into `ff_klat`. At the
next frame's start the spine ORs what was seen into the engine's map - one
frame of the key, as a typed key's is - but only a Shift the engine was NOT
handed last frame (`ff_khand`): one held then and let go since has had its
press, and a frame more of it would join it to the next tap. The engine
itself still calls no kernel slot.

Where (`ffe_kwait`, `ffe_ksamp`; half refresh):

- **in the wait for a rise**, a round every 400 PIT counts until 3,072 counts
  (2.6 ms) before the rise the wait is for, reckoned once from the last
  present's sample and the card's refresh. Inside that the spin is
  `ffe_vr`'s own, untouched. The guard is wide and the target never moves
  on: the first build's was 1,280 counts and re-aimed at the next refresh
  when a round passed one, and lost a refresh in 2% of waits;
- **after the model's steps**, in an image that is not long (1.3k clocks);
- not when the wheel has spent the wait, nor in a long image, nor before a
  wait `ffe_passed`'s count says is nearly over: a clock read there is 365
  clocks at the worst moment.

What it costs was measured as it was placed. Sampling after the steps and
half way through an eventful image, with a clock read at the door of every
wait, caught 60, 59 and 59 of 60 taps of 12 ms and took the VGA from 5-6
late frames of 768 to 8-11. With no sample in the work at all the VGA was
back at 5-6 and the taps were 54, 50 and 55. As built - one sample after the
steps of an image that is not long, the waits' rounds, no clock read at a
door - both hold: the table below, and section 24's frames.

**The tap table** (`ffe6.py`, 60 taps a row at random phases over 3,500 to
4,800 frames of play; flips the model was handed):

| a Shift held | 4 ms | 12 ms | 30 ms | 60 ms | 120 ms |
|---|---|---|---|---|---|
| before (CGA) | 8 | 20 | 55 | 60 | 60 |
| VGA | 44 | 59 | 60 | 60 | 60 |
| CGA | 43 | 59 | 60 | 60 | 60 |
| Hercules | 41 | 60 | 60 | 60 | 60 |

**The blind time** is the part of a frame that works rather than waits, and
a tap that falls wholly inside it is lost - it was never in any map. In an
ordinary frame that is the camera, the display and the compose (30k to 60k
clocks, 6 to 12 ms) and the 2.6 ms guard with the present's writes and the
sound after it (about 6 ms); in a long image - a strike's - the whole frame
is blind, 28 ms on the VGA. At every refresh nothing is sampled in the
waits: a frame is one refresh and its own map is that often.

## 28. Sound by state (E8)

**What plays is the STATE's, not the events'.** E4 cut the music on events:
a mode's start cut to its theme, `EV_MODE_END` and every ball served went
back. `tests/flipper/ffe7.py` drove the game through its states and read the
sound module's own state, and events alone were wrong three ways:

- a ball LOCKED in the middle of a mode is served again, and "a ball served
  goes back" ended the mode's music with twenty seconds of the mode left;
- a drain ends a mode with no `EV_MODE_END`, so the mode's theme played over
  the bonus until the next serve;
- the Singularity's song was never heard: its cut waited behind the jackpot's
  sting (2.9 s) and the serve that follows a lock (1.5 s) had already said
  "back".

So once a frame the engine says which song the state WANTS
(`ffeng.asm ffe_muswant`, about 220 clocks by the instruction count), first
row that applies:

| state | song |
|---|---|
| the game is over | the attract loop (`FFU_ATTR`) |
| an event's own song is running (`FFU_EVM`'s second byte a song: the Singularity's) | that song, for one pass of it - `FFU_SINGT` seconds of the model's clock, 23 - unless the ball is lost first |
| a mode runs | the mode's (`FFU_MODE0` + the mode - 1) |
| otherwise | the table's (`FFU_PLAY`, Gravity Well) |

`FFE_FRAME` hands it back in SI's high byte, only in the frame it CHANGES
(`[ffe_mwl]`; forgotten when the spine starts the music afresh - N, U, a new
game - so it is said again). The spine (`flipper.asm ff_music`) cuts when it
is not the song it last asked for: away from the table's song `fs_cut` with
`FSC_BAR | FSC_HOLD`; from one cut-in to another `FSC_BAR` alone (one held
song, the music agent's `INTERFACE.md`); back by `fs_back` with `FSC_BAR`,
where the table's song left off. Stings are still an event's (`FFU_EVM`'s
first byte) and go first, so "the start's sting, then the mode's theme" is
one frame's two calls. `sfx.map`'s `back` and `mode` words are read by nobody
now; a song the table left out is the table's own.

**The engine's own effects** (sfx.map's rows with no event number, `FFSO_*`,
a pair each after the events' in chunk `SFX`): a flipper's THUNK is its KEY
going down (`flipl`, `flipr`; `flipdn` coming up) - the model's `EV_FLIP` is
the ball struck, many a second in a cradle, and is silent, so before E8 the
flippers made no sound at all; the top lanes' turn (`lanechg`) with a press
while a lane is lit; a wormhole's eject (`wormout`: `EV_EJECT` with argument
1 or 2); the tilt's warning (`tiltwarn`, with the words DANGER / ONE MORE
TILTS) on a nudge that leaves the meter within `TILT_ADD` of `TILT_MAX`.
`extra` has no caller: Event Horizon's rules award no extra ball. (`bonus` is the bonus's
tick: section 95.2.)

**The song the sound opens with** is the one wanted then, not the table's:
section 68.

**A new game.** A game that was over stayed over - Esc and a twenty-second
load were the only way on. R (the page's key) or Enter in `FFST_OVER` resets
the model where it stands (`ffe_newgame`: `Sim.reset`) and `FFE_FRAME`
answers `FFX_NEW`; the spine starts the table's song from its top. The best
score (`ffe_hi`) is shown on the status page (29); it is the first of the three
the settings file keeps (95.3). (Any other key begins a game too: 98.1.)

**The jackpot** (`EV_JACKPOT`, 39) had never fired in a replay. The test
build's hook is `ffe_tmoved` (`FF_TEST` only): the host writes the rules'
words (a lock lit, the mode) and the ball's place - the hole's mouth, the
drain, an orbit's foot - and sets `[ffe_tjk]`; the engine forgets what the
physics remembered of the ball's old place, and the NEXT STEP is the model's
own capture and award. Seen that way: argument 1 (the Gravity Shift hole)
scores 10,000 and gives the `jackpot` effect, the `sjackpot` sting over the
mode's theme, the words JACKPOT / 10000 and the `jackpot` clip; argument 2
comes with `EV_SINGULARITY`, whose words and clip (`singular`) are the ones
shown (`FFWF_ARG1` keeps the jackpot's to argument 1 - before, the later
event's clip replaced the Singularity's and `singular` could never play).
Either lights the jackpot's lamp for a second and a half (`FFJ_FL`'s fifth
row, bit 7: that lamp whatever the argument). That flash is the ENGINE'S: the
lamp's record says only "the wanted shot's blink". (The Singularity's jackpots are
arguments 3 and 4: section 94.1.)

**Checked** (`ffe7.py`, by state and by every call the spine made of
`fs_sfx`, `fs_sting`, `fs_cut`, `fs_back`, `fs_song`, with its registers): the
first frame; a ball in play; a lock; each of the five modes starting, playing
its theme and ending; the jackpot inside Gravity Shift; a lock in the middle
of a mode (the sting, no cut away); a mode replaced by a mode (a cut not
held); the Singularity, its theme, and the table's song when its pass ends; a
drain; a drain in the middle of a mode; game over, the attract loop, the best
score; R and the table's song from its top. 57 checks on the CGA, 55 on the
VGA and the Hercules (speaker) and 55 on the Hercules with a Sound Blaster
(the AdLib): none failed.

**`fs_pause` priced** (`ffe7.py --only pause`: 12 pauses at random places in
Gravity Well, the spine's call to its return): the AdLib's batch 8.0k clocks
mean, 6.2k least, 11.1k worst; the speaker's one tone call 1.9k. It fits:
the frame it runs in is the frame P was pressed, which takes no step,
composes nothing and presents nothing (`ffe_keys` answers before the frame's
work), so that frame is `fs_frame` (30k worst on the AdLib) and this.

## 29. The display's words (E8)

**Sixteen columns want a font four dots wide, and the canvas makes that one
nearly free.** The canvas is 2 bits a dot, four dots a byte: a 3 x 5 font on
a pitch of 4 is ONE CANVAS BYTE a character a row - five bytes stored whole
with their ground, no pairs, nothing read back (`ffdmd.inc fd_smalld`,
`fd_font3`; the drawing is `tools/ffdmd.py FONT3`, held by its `--selfcheck`
to the table's own `ehart.F3`, which is the page's `font3`). Fewer columns of
the 5 x 7 font was the other way: ten, which is what E4 had, and every
message of the page had to be re-fitted by hand to say less. So the SCORE
stays 5 x 7 (ten columns is a score of 9,999,999 with its commas) and the
WORDS are 3 x 5, sixteen columns - the page's own strings, as they are.

**The layout was the page's lower display** (`sim/ffui.js drawDisplays`, the
helm); since section 107 it is every table's frame, a row lower, each line in the
middle by its dots. On the one canvas both glass displays show:

| dot rows | |
|---|---|
| 1-7 | the score, 5 x 7, bright |
| 9 | a dim rule |
| 11-15 | line A of the words, bright |
| 17-21 | line B, mid |
| 23 | the mode's clock: three dots a second left, 60 for the 20 |

**The words** (chunk `SCENES` #0; `tools/fftable.py OBJECTIVES`, `MESSAGES`):
an event's message for three seconds - `ffui.js`'s `a` and `b` lines, with
three it has no words for (GET READY / BALL n, DANGER / ONE MORE TILTS,
JACKPOT / 10000), SHOOT AGAIN on a ball saved (the page says PLUNGE AGAIN)
and the score under GAME OVER - else the OBJECTIVE, `ffui.js`'s `small` pair; and
the objective TAKES TURNS with a status page, four seconds and two (by the
clock: section 55): BALL n
LOCK n Xn (the page's upper display's line) and HIGH and the best score. A
ball's end takes the message showing down (`FFW_EV` 0FEh), as the page
empties its queue. Paused, PAUSED / P RESUMES.

**Figures** are bytes of 80h up in a line (`FFWC_*`): the ball, the ball just
ended, the locks, the multiplier, a mode's seconds, and three that run to
the line's end in figures with commas (the bonus, the best score, the
score). `ffe_dcomp` fills them in when a line is sent.

**Composed only when it changes, written through the existing budget.** The
signature is which text and one word summed from its figures; a line is
composed and sent (`FFV_DTEXT`) only when that changes, ONE line a frame and
only in a frame with `FFE_DLINEC` to spare, and the module draws only the
characters that differ from its copy of the line. In a LONG image (24) the
text is not looked at on any card. Priced: `ffe2.py --frames` has the
display at 7.2k / 20.5k / 42.5k clocks a frame on the VGA (mean / 95th /
worst; 6.8k / 19.8k / 43.1k with E4's ten columns), 6.4k / 20.4k / 46.8k on
the CGA and 7.5k / 23.6k / 38.7k on the Hercules. By the instruction count a
character drawn is about 330 clocks and one looked at 100 - not measured
apart.

## 30. The camera frames a display for a clip (E8)

*(Replaced by section 43, and the camera under it by section 49.)*

**What it did:** the camera followed the ball's place, and a held ball's
place is where it was caught. In the hole that is the HOLE framing, which
shows the upper display whole - by luck. A ball served after a lock sat in
the lane with the clip still running and the camera wherever it was.

**Now** (`ffe_display`'s first part; `ffe_camera`'s first lines):

- A clip an event asks for WAITS (`[ffe_clipw]`) while `[ffe_cliptg]` makes
  the line the camera frames the MIDDLE OF THE DISPLAY NEARER THE BALL. The
  camera's own rules then choose the framing that shows it, as they do for a
  ball - no new rule, and one compare a frame when no clip is about.
- The clip starts in the frame the camera RESTS on that framing (`[ffe_cam]`
  = `[ffe_goal]`), and `FFV_DSHOW` now answers the module's clip state, so
  when the clip ends the camera goes back.
- Back is not to where the ball was caught but to where it will NEXT APPEAR
  (`ffe_play`, the page's `moveCameraGoal`): a wormhole's other end, the
  plunger's lane for a ball lost or locked - the camera is there first.
- A wormhole's transit is 0.7 s: its clip starts at once, on whichever
  display the view has, and the camera leads to the exit instead.
- A ball that moves stops the clip, as before.

**Not solved then, and the table's:** the clips were 2 to 3 seconds and the holds
1.5 s (the hole) and 0.7 s (a wormhole). The holds are their clips' length since
section 42.

## 31. The Hercules's pose store, and the refusal exercised (E8)

**The store rides the ball's blur frames' claim** (section 23's plan): the
Hercules's poses are a band of their own that holds no line (`ART` #2), the
spine makes the blur frames' claim that much bigger and reads the band into
a segment over its tail (`OSAPI_SEG`, `SEG_SUB`: nothing adds to a segment),
and the link block carries the store's segment apart from the picture's
(`FFL_POSE`; on the CGA it is the second claim, as before).

| the Hercules's claims, bytes | before | now |
|---|---|---|
| the ball's blur frames | 30,208 | 60,752: 29,952 of frames, 29,766 of poses (the scoops with them), the read's cluster |
| the picture's second half | 65,536 (46 bytes free) | 36,864 (28KB free to 64KB) |
| free in the store's claim | 46 bytes | 4.7KB (worked out from the sizes, not read off the heap) |

The launch still holds 8 claims and about the same bytes; what changed is
that the next prop has room, and the picture's second claim has 28KB for
whatever is not a pose. `ffe2.py --played` on the Hercules after the move:
359 images at half refresh, every sprite in the pose the guest reports, none
wrong.

**The refusal, run for the first time** (`ffe7.py --only refuse`, MartyPC's
256KB 5150 with a CGA): Enter answers "Needs 310K of free memory: has  95K."
in the window and a toast; `ff_load` is never entered and int 13h's counts
are the same before and after; no claim is held and no part is fetched; a
second Enter answers the same; the window closes from its menu.

**And the window had not been showing any launch's answer.** Looked at, the
refusal's sentence was not there: since E6 `ff_paint` filled the load's bar
before the answer's line and the fill took DX, the line's place, so the
sentence was drawn far below the window and clipped (only the toast said
anything). The fill keeps DX now; the picture `build/flipper/e8-refused.png`
has the sentence in the window. `ffe7.py` reads the sentence's bytes and
takes that picture; it does not judge the pixels.

## 32. Scoops and the mood (E8)

**The scoops** (`scoop0`, `scoop1`; CGA and Hercules - the export says `vga:
none`). The record gives a STATE, not an event: sprung while the ball is
over that orbit's foot and going down, the test the model's damper makes.
That is a few steps, so the pose is held for a slingshot's frames from the
last of them (`FFJK_SCOOP`, `FFJD_C`: 6 frames at the export's 35) or nobody
would see it. The test is five instructions an image in `ffe_props` (about
120 clocks, not in a long image); the pose then counts down with the struck
props', so a ball fed costs no full walk. Class AMBIENT, the record's.

**The mood** is a prop that is no box (`FFJK_MOOD`, `FFJF_W` = 0): pose 1
while mode 3, Lights Out, runs.

- **VGA:** the table art's 64 DAC entries taken to 5/16 (`sim/ffui.js
  buildPalette`; the scale is the record's, the dim colours are made once at
  `FFV_INIT`), SIXTEEN A PALETTE WINDOW (`ffv_moodw`, 114 clocks a colour:
  1.8k a window for four windows, twice a mode), after the lamps and before
  the cycles and not in a long image. The display, the lamps and the cycles
  keep their colours: the lights that are left are the ones that matter.
- **CGA:** the plan's reduction was "a border flash or nothing". One
  register does better: the colour select's intensity bit (3D9h, 30h to
  20h) takes cyan, red and white to their dark halves for the whole glass.
  It is written in the sync after the pose is asked (`FFV_FLIP`), so the
  glass changes whole. An EGA running this module ignores the write.
- **Hercules:** nothing; the mode's lamp and the display say it.

## 33. Loading: the file's order (E8)

*(Section 93.2 merges them, and 102 has the file's order now.)*

**Merging two chunks' reads (section 20) was not done here, and is not a load
module's job:** every read is the spine's (`ff_read`), and a merged read
wants a buffer for two chunks' packed bytes. The claims are sized to one
chunk unpacked and a launch holds all eight, so it means reading a group
into the group's biggest claim and moving each chunk's packed bytes to the
top of its own before unpacking - about 60 ms a 30KB move against 220 ms a
call saved. Worked out per card: the VGA could merge the clips and the two
maps (2 calls), the ball with the first band (1) and two pairs of bands if
its band buffer grew from 49KB to 64KB (2): 5 of the 11 calls over the
floor. It is a change to the spine's load order and to the file's, and is
left for a pass of its own.

**What was done is the file's ORDER.** What every card reads (the clips, the
two maps) lay at the file's END and was read FIRST: a seek across the whole
file and back. It now follows the head, and each card's own chunks follow
that, so a launch's reads run forward.

| launch to the first frame, MartyPC, a 360KB floppy | VGA (floor) | CGA | Hercules |
|---|---|---|---|
| before (section 20) | 19.8 s, reads 13.6 s | 13.1 s, 7.4 s | 16.0 s, 9.1 s |
| now | 19.0 s, reads 12.6 s in 11 | 12.9 s, 7.6 s in 7 | 16.1 s, 9.3 s in 7 |

(The Hercules reads one chunk more than it did, its pose store.)

## 34. Measured with E8 in (2026-12-22)

MartyPC; half refresh, everything on; the VGA's figures are floors.

- **The model's trace** after the last change that could touch a step:
  20,000 steps a card, every one of the 17 values the same on all three.
- **The replayed frame** (`ffe2.py --frames`, 768 frames): late frames VGA 6,
  CGA 4, Hercules 7 (section 24: 5 or 6, 5, 5 to 7). What E8 added to every
  frame of play is about 0.5k clocks by the instruction count, not measured
  apart (the song wanted, the flippers' key test, the scoops' test, the
  camera's one compare); the display's words are not looked at in a long
  image, so they are not in the frames that are late.
- **The played game against the picture** (`ffe2.py --played`, 359 images a
  card, flippers worked every 20): none wrong on any card at half refresh,
  with 83, 233 and 225 of them judging a display with the new lines on it.
- **The scripted path** (`ffe1.py`): 239 images a rate a card and the fine
  scroll on the two ring cards, none wrong.
- **One run in three did not take the 2 key** between the two rates of
  `ffe2.py --frames` (the VGA's; section 18 saw the same once on the
  Hercules): the test engine was still holding from the replay. Not
  explained; the shipped engine has no such state.

## 35. kern_mega: what E7's and E8's far calls need (by reading; nothing run)

*(Two tables have run there since, on a VGA: section 9 has what has and what has not.)*

The engine calls INTO the spine (`FFL_KCB`, `FFL_SCS`, `FFL_SDS`: `ff_ksamp`).
For that to work where every segment is a selector:

1. **`FFL_SCS` must be a CODE selector.** The spine stores its own `cs`
   while it runs `ff_load`, which is one. The same is not true the other way
   round and the parts standard already covers it (`op_cseg`).
2. **`FFL_SDS` is the spine's data selector**, loaded by the callee from BX;
   the engine reads the far pointer through DS, never through CS.
3. **They are valid for one launch.** The link block is written at every
   launch, after the last claim, and nothing claims inside a bracket, so
   neither the spine's region nor the carve can move under a stored value.
4. **`ff_ksamp` calls `OSAPI_KEY_MAP` from a far-called proc of the primary
   segment.** That is an ordinary API far call with DS = the spine's own; it
   is not the item in section 9 (the map written through the ENGINE's
   selector), which stands.
5. **`pushf` / `popf` round it** change nothing a protected-mode task may not
   change (IF is the kernel's to honour).
6. **The wait's guard is in PIT counts**, so a faster CPU and a dearer API
   call change how many rounds fit, not where the wait ends.

E8's own: `FFL_POSE` is an `OSAPI_SEG` `SEG_SUB` selector over the blur
claim's tail, asked for before the picture's claims (as the sound's are
asked for before the ball's); `OSAPI_FILE_READ_SEQ` and `OSAPI_DECOMP` then
write through it, which is section 9's item 4 in a new place. The mood's
port writes and the new verbs' arguments carry no segment.

(What stood open here, the CGA's start address written every refresh with the ball at
half, is section 67.)


## 36. The ball's planes as a stream, and a copy's rows as straight code (E9, VGA)

*(Section 89 replaces the stream and its reader, and what a copy's row is.)*

Section 24's list had "the ball's planes as a stream": every VGA compose
writes the frame's four planes into the compose buffer, 52 runs of a roll
frame (64 of a blur frame), and a run was an address read, an end test, an
add of the plane's base, a length, `REP MOVSB` and a jump back - about 100
clocks beside its bytes.

**The `BALL` chunk's run lists are a stream now** (`tools/fftable.py
vga_runs`; `FF_ABI` is 3). For each of a frame's four planes: a byte, the
runs that follow; then two bytes a run - its LENGTH, and the SKIP to its first
address from where the last run ended (from row 0's address 0 for the first; a
row is 80 addresses; a skip over 255 would be carried by runs of no length,
and none is). No address, no end mark. The pixel bytes are as they were, and
the roll frames still share one list. The chunk is 1,468 bytes smaller
unpacked (30,004 to 28,536).

**The reader is straight code** (`ffvga.asm ffv_planes`): `FFBV_MAXRUN` (20)
blocks of twelve bytes - load the pair, add the skip, `REP MOVSB` - entered
that many runs from its end, once a plane (`ffv_unrolled`'s way; nothing is
written through CS and nothing is generated). The tool refuses a frame with
more runs a plane than the reader has blocks; the build stops if a block is
not twelve bytes.

**A latch copy's rows are straight code too** (`ffv_lcopy`, `ffv_pcopy`: one
routine now, `FFV_UCOPY` = 64 rows of eight bytes, entered by the rows asked
for, more than 64 by going round; 32 since 60.8). A row's loop was its `REP MOVSB`, two adds,
a count and a jump back - 20 of its 50 clocks were the jump and the queue it
empties. Every copy on the VGA goes through it: the compose's three or four,
the ball's write, a pose's, the wheel's calibration.

**Measured** (`ffe2.py --frames`, half refresh, 768 frames; and a profile by
logged breakpoints on the routines' own labels, the same replay):

| the VGA's compose, clocks an image | before | now |
|---|---|---|
| mean / 95th / worst | 17.8k / 26.7k / 33.5k | **15.7k / 23.5k / 29.0k** |
| a plane of a roll frame (13 runs, 42 bytes) | about 2.4k | 1.73k |
| the ball's write, mean / 95th / worst | 3.5k / 6.7k / 18.9k | 3.2k / 6.1k / 15.2k (with section 38) |

At every refresh a frame's two composes are 30.0k (34.0k).

**What a compose is made of now** (the median one, 19.0k - the mean is
lower: an image the ball did not move in composes nothing): 2.4k to 3.8k
before the first copy (the box's place, the idle test, the union's bounds:
about a hundred instructions with memory operands, and the walk of the owed
sprites when there are any), the union's copy 2.4k to 3.1k, the old box's and
the new one's 1.5k to 1.8k each with 0.4k to 1.0k of set-up between them, the
planes 7.8k (the first carries 0.9k of set-up), 0.9k after. **A run is still
about 67 clocks**, not the 38 the instructions add up to: twelve code bytes
are 48 clocks of fetch on this machine.

**The next cut, measured and not built.** In the six dearest composes of the
replay the UNION's copy was 3.8k to 7.9k: a fast ball's two boxes still meet,
and their union is two or three boxes' area, copied in and copied out. The
boxes cannot be written apart while they meet (the overlap would be written
twice). What would do it: the new box composed alone - the glass under it,
with the part the old ball is on taken from the old box's save area - and the
old box's own strips beside the new one (two rectangles, usually) put back
from its save area; no address is written twice and no union is copied. By
the copies' sizes it is 3k to 5k of a strike's compose and 1k of its write,
and nothing in an image the ball crawls in. It is `ffv_v_ballc`'s `.n2`.

## 37. The faces' normals, kept (E9)

*(Section 92.3: a place a round of the wait, not one an image.)*

*(Section 91: the hit reads an entry into registers and keeps its angle's cosine
and sine as well.)*

A flipper's face has a normal for each PLACE of the flipper and each side,
and nothing else changes it: the model works it out at every hit with four
multiplies (`Sim.flipper_hit`; `ffphys.inc ffp_fnorm` is those lines). The
port remembered the last one for each flipper, which a flipper at rest uses
and a flipper in its stroke does not.

**Now it is a table** (in the engine's own segment; since 85.3 in the table's room there,
`[ffp_ntb]` a flipper): eight bytes
a place - nx and ny for side 1, then for side -1 - for the places 0 to
`SWING` of each flipper, 163 + 163 + 206 of them today, 4,256 bytes of a
4,352-byte pool. `ffp_setup` shares the pool out by the table file's `SWING`s
and marks every entry 8000h, "not yet" (no 1.14 component is that); a flipper
the pool has no room for is worked out at every hit as before. **Every entry
is `ffp_fnorm`'s own answer**, from the angle the hit itself makes of the
place - so the table holds the model's values by construction, and
`tools/fftable.py` builds nothing. An entry is made the first time a strike
meets it, or by `ffp_nfill`: one place, both sides, in every image that is not
long, until all are there - 532 images, 15 to 21 seconds of a launch, about
1.7k clocks each by the instruction count.

Why not all at `FFE_INIT`: it was built that way first and 1,064 normals were
about 0.25 s of every launch (the launch's time less its reads and its
unpacking, before and after). Why not in the table file: 4KB more to read is
the same quarter of a second, four clusters of the disk, and the head has no
room for it.

**Measured** (`ffe2.py --cost`, 4,096 steps, the table full; clocks, mean):

| a step with a flipper struck | before (section 25) | now |
|---|---|---|
| VGA | 20.1k | **19.2k** |
| CGA | 21.1k | **20.3k** |

The step trace matches on all three cards (20,000 steps a card): entries met
both ways - made by the strike, and read.

**Cost:** 4,352 bytes of the carve on every card, the Hercules's too (93KB
free at the first frame there before; about 88KB now, reckoned).

## 38. A flipper's change of pose as rectangles (E9, VGA)

*(Section 89: the lists are behind the ball's chunk, for both tables, and have as many rectangles as pay.)*

Section 24's list had "a flipper's pose stored by its own columns". Looked at
on the poses themselves (`tools/fftable.py`, the VGA's boxes): a lower
flipper is a slanted bar in a box of 14 addresses by 42 lines. A change of
pose copied the lines either pose is on, the box wide - 420 to 590 addresses -
and the addresses in which the two poses DIFFER are 170 to 220.

**What was priced and not built.** Columns: a strip of the box by its own
lines loses - the bar is nearer level than upright, so strips of 1 to 5
addresses cost 1.1 to 2 times the whole lines (a row's fixed 33 clocks is
paid once a strip). Runs a line: the fewest addresses, but the copy's two
segment registers are both VRAM's, so a list of runs is read through DS
switched back and forth every row, and a row's block is 22 to 26 code bytes -
about 100 clocks of fetch against the 33 it replaces. It wins on a whole
stroke and loses on a step between neighbouring poses.

**What is built: rectangles.** For each pair of a flipper's poses
`tools/fftable.py change_rects` finds, by a search over every way of cutting
the box into bands of rows, the cheapest cover of the addresses that differ
by at most `FFJR_MAX` (3) bands, each as narrow as its own rows' columns, at
the copy's measured prices (150 clocks a rectangle, 33 a row, 17 an address).
It checks that every address that differs is in exactly one rectangle. The
VGA's `FLIP` chunk carries them after the sprites that meet (`FFJ_BYTESV`,
`FFJR_*`): a count of flippers, `NPOSE` x `NPOSE` words a flipper - where the
record of (the pose on the glass, the pose wanted) is - and the records, each
rectangle as it is copied: where in a pose's box, where on the glass, how
wide, how many rows. 1,048 bytes of the head; `ffv_pone` pays a flipper by
its pair's record, a prop the old way (a prop's box is small: priced, the
rectangles buy 0 to 0.5k there).

| a lower flipper's change, clocks by the copy's prices | the lines, the box wide | rectangles |
|---|---|---|
| to the next pose | 6.3k | 5.4k |
| two poses on | 6.9k | 6.1k |
| three | 8.0k | 6.8k |
| rest to up in one image | 11.5k | 8.6k (measured: 8.7k and 1.9k of set-up, against 11.9k and 1.5k) |

The upper flipper's are 5.9k to 8.6k against 4.4k to 5.7k.

**The glass must show ONE pose for a pair to mean anything**
(`[ffv_shown]`). It does not when a box of the ball's was patched to a pose
that was then replaced before it was paid (`ffv_ppatch` sets `[ffv_ptouch]`;
`ffv_posereq` then marks the flipper 0FFh): that change is paid the old way,
the box wide, as the first one after `FFV_SHOW` is.

**A flipper worked while out of the view costs nothing when the view comes
back** and it is where it was: the pair is (a pose, the same pose). Before,
the lines owed since it left were copied the box wide - 11.9k clocks, in the
frame the camera arrived at the flippers with the ball. Four of the five
dearest writes of the replay were that.

**The ring cards: not carried** *(they are now: section 90.3)*. A row of `ff6845.inc ffv_wlines` is about
110 clocks beside its bytes and a byte 13: the bytes are under two thirds of
a change, a rectangle's own start (a multiply, the bank, the store's line) is
about 600, and three rectangles save 1.3k to 1.6k of bytes for 1.2k of
starts. By the instruction count, not measured. What a ring card's change
wants is a cheaper row, which is `ffv_wlines`' own.

## 39. Loading: merged reads were built, measured and taken out (E9)

*(Section 93.1: what it did not see is why a call costs what it costs. Reads are merged again, and it pays.)*

Section 33's plan - a group of chunks in one `OSAPI_FILE_READ_SEQ`, into the
last one's claim, each unpacked from there into its own (`OSAPI_DECOMP` takes
a source in another segment, so nothing is moved) - was built: the clips and
the two maps in one read, and on the VGA two pairs of bands in a band buffer
made 64KB. Reads went 11 to 7 on the VGA, 7 to 5 on the CGA, 7 to 6 on the
Hercules.

**It saved nothing** (the same session, the same harness, HEAD against it;
MartyPC, a 360KB floppy):

| | HEAD | reads merged |
|---|---|---|
| VGA: launch to first frame / in reads / int 13h calls | 19.03 s / 12.60 s / 30 | 19.18 s / 12.49 s / 29 |
| CGA | 12.38 s / 7.01 s / 19 | 13.09 s / 7.22 s / 18 |
| Hercules | 15.52 s / 8.73 s / 20 | 15.99 s / 8.74 s / 20 |

Four reads fewer are ONE int 13h call fewer: `OSAPI_FILE_READ_SEQ` already
reads to a track's end, a chunk's end and the next one's start are in one
track more often than not, and the second call for that track waits for
nothing the first did not. Section 20's "0.22 s a call" was the calls
themselves; the seams between a launch's reads are not where they are. The
code is out of the tree (600 bytes of the spine and 16KB of the band buffer
for no time).

**What a launch's reads do move with** is where the file lies on the disk.
This round's package is one cluster longer; `EVENTHZN.FFT` follows
`FLIPPER.O88` on the floppy, so every chunk moved a cluster, and the second
collision map's 12 sectors now cross a track they did not: 0.42 s became
0.80 s (the CGA's and the Hercules's launches read it at that phase; the
VGA's does not lose it). Writing the table file FIRST on the game disk
(`tools/os88disk.py`'s argument order, in the Makefile) pins its tracks
whatever the package weighs. (Done: section 47.)

| launch to the first frame, as it is now | HEAD | now |
|---|---|---|
| VGA | 19.11 s, reads 12.60 s | 19.12 s, 12.61 s |
| CGA | 12.38 s, 7.01 s | 12.71 s, 7.41 s |
| Hercules | 15.53 s, 8.74 s | 15.93 s, 9.14 s |

**Kept from it:** the VGA's band buffer is given back when the table is in
VRAM (`ff_main`; a mem slot is legal in a bracket, SPEC.md 53.7, and a free
moves nothing): 48KB more free for the game's length, six claims held, not
seven.

## 40. Measured with E9 in (2026-12-22)

MartyPC; everything on; the VGA's figures are floors. One run each unless
said.

- **The model's trace:** 20,000 steps a card, every one of the 17 values the
  same on all three, after the last change.
- **The replayed frame** (`ffe2.py --frames`, 768 frames, half refresh): late
  frames VGA 6, CGA 5, Hercules 7 (section 34: 6, 4, 7; the VGA's runs of
  this round's builds were 6, 4, 7, 6, and HEAD's 5). The count has not
  moved: the frames that are late are four struck steps' frames, and what
  was cut from them is 3k to 4k of the 8k to 14k they were over by.
- **The VGA at every refresh**, which a faster machine will be given
  (section 17): 124 late of 768 (HEAD, the same day: 262). Composes 30.0k a
  frame (34.0k), the ball's writes 4.9k (5.2k).
- **The worst frame's parts, VGA** (the frames `--frames` lists as late; HEAD
  beside them): the model's steps 68k to 76k (65k to 77k: four strikes, the
  model's own arithmetic, 0.9k a struck step less where a stroke was under
  it), the compose 25k to 27k (28k to 33k), the ball's write with the pose
  copies 14k to 16k (13k to 18k), the sound 4k to 8k, the camera 3k, keys 2k:
  141k to 146k of work in a 136k frame (144k to 150k). Section 36's union is
  the next 3k to 5k; after it the strike is the model's.
- **The played game against the picture** (`ffe2.py --played`, 359 images a
  card, flippers worked every 20): 0 wrong at half refresh on all three in
  the last run, with 221, 205 and 195 images a sprite changed pose in and 18,
  18 and 17 of the 18 flipper poses seen. **The CGA's check is not always
  clean, and was not before this round:** in 3 of 11 runs of this round's builds and
  in 2 of 9 of HEAD's, one or two images had the right spinner (sprite 33, class
  FAST, world 272 to 291 by 341 to 347) in a pose the check does not allow -
  the module's own answer `[1, 1, 0, 0]` against a guest that asked 0, was 0,
  is 1. The CGA's module is HEAD's byte for byte but the ABI's number. It is
  the wheel's and the spinner's, not looked into here.
- **The scripted path** (`ffe1.py`): 239 images a rate a card and the fine
  scroll on the ring cards, none wrong. **`ffe7.py`:** 57 checks on the CGA,
  55 on the VGA, none failed.

**The 2 key between the two rates** (sections 18 and 34). Not found, and not
seen: 35 presses made as `ffe2.py --frames` makes them - 24 after short
replays, 11 after whole 768-frame replays with the same logged breakpoints
and the same pause the model's record takes - and the fourteen `--frames`
runs of this round, on three cards, lost none; before each of the 11 the test engine's `[ffe_tgo]`
was 0 and its frames were counting. The engine's side reads right: a key's
press is an edge in `ffe_keys`, which every frame that is not a test batch or
a hold runs first. So the harness no longer ends a run on it:
`ffe1.py Game.setting` presses up to three times and, for a press not taken,
prints the settings, the engine's frame count across the press, the test
engine's hold and CS:IP - and clears a hold that is still standing, since a
holding test engine takes no key at all. The next loss will say which it was.
`ffe2.py --frames` and `--cost` also wait for section 37's table to be full
before they time anything.

**Memory and the disk.**

| | HEAD | now |
|---|---|---|
| the engine part | 43,248 | 47,838 (the normals' 4,352; the rest 238) |
| the VGA's module | 14,038 | 15,596 (the copies' and the reader's straight code 752, its `FLIP` copy 512, the rest 294) |
| the spine | 10,024 | 10,044 |
| the CGA's, the Hercules's, the load module | 13,920, 15,254, 441 | the same |
| the carve, every card | | 4.6KB more |
| the VGA's ball claim | 31,028 | 29,560 |
| the VGA's band buffer at the first frame | 49,152 | given back |
| the head, of 20,480 | 18,590 | 19,638 |
| `EVENTHZN.FFT` | 286,543 bytes, 280 clusters | 286,543, 280 |
| `FLIPPER.O88` | 36,828 bytes, 36 clusters | 37,291, 37 |
| the 360KB game disk, of 354 clusters | 317 | 318 |

Free at the first frame, reckoned from those and section 23's table, not
read off the heap: VGA about 228KB (185KB), CGA 151KB (156KB), Hercules 88KB
(93KB). The pre-check's figures (`FF_NEEDKB_*`) stand: the carve is not in
them, and the VGA's module and ball claim moved against each other.

## 41. The engine part's split, planned (E9; nothing is moved)

*(It was not split so. What grew was a table's, and it went into the table's file: 84, 85. The
normals' table went into the table's room with it. The speed test, `ffe_speed`, is gone: 101.2.)*

The engine part is 47,838 bytes of the 64KB a part may be: 17,384 of code,
5,622 of tables and state, the normals' 4,352 and the table's head, 20,480.
**No `FF_TEST` code is in the shipped part**: every test routine is inside
`%ifdef FF_TEST` (the test build's part is 58KB). Seven bytes of test STATE
are (`ffe_tgo`, `ffe_tn`, `ffe_ti`, `ffe_tjk`: the harness reads the first in
either build).

Any part's code can work on the engine's data: a verb is entered with BX =
the callee's data segment (5.2), and the engine reads nothing through CS. So
a split moves CODE, and what it costs is the crossing: a far call, `retf`
and the verb's `push ds` / `mov ds, bx` / `pop ds` are about 100 clocks on
this machine with the segment's load, 60 more for a verb that goes through
`FF_VERB_IN` and a link word. The rule is the frame's: what an image runs
stays; what a launch, a key or a state's change runs may go.

| what | bytes | runs | where | the crossing |
|---|---|---|---|---|
| set-up: `ffp_setup`, `ffe_speed`, the events' reach and the first framing in `FFE_INIT` | about 1,400 | once a launch | the LOAD module, which is fetched and dropped inside a launch - so they leave memory, not only the part. They need the head and its inline chunks, which are in before the load module goes on every card; the Hercules's launch holds its eight claims by then, so they cannot be a part of their own | none in a frame |
| `ffe_wcalib` (222) | | the first image | stays: it times the glass, and the load module is gone on the ring cards | - |
| the scripted path: `ffe_path`, `ffe_pick`, `ffe_nextseg`, `ffe_place` | 412 | T and H, a development chunk's | a second engine part, in the carve | one an image, only while the path runs |
| the display's words: `ffe_display`'s lines, `ffe_dcomp`, `ffe_objective` | 928 | looked at once a frame, composed when a line changes | the second part, behind the signature test, which stays | one in a frame a line changes in |
| the rules: `ffp_rules_all` | 1,270 | a step with an event, a clock due or a flipper key pressed | the second part | one such step: 100 clocks in about 1k; a strike is an event a step, so 0.4k of the worst frame - the last to move |
| `ffe_newgame`, the pause's and the mood's branches | about 100 | a key | the second part | none in a frame |
| the step, the flippers' test, the move, the camera, the poses, the props' walk, the wheel, the lamps, the sound's events | about 13,000 | every image | stay | - |

The second part would be about 2,700 bytes of code and costs the carve
nothing (it holds the same bytes); the set-up's move gives 1,400 back. Both
together take the engine to about 43.7KB.

**The head is what fills the part**, and the first thing to move when the
part is short of room: 20,480 bytes the engine reads through DS at the
offsets the link block gives it. It cannot go to another segment without a
segment override on every read of the camera's record, the pole map and the
physics's constants - or the hot ones copied into the engine at `FFE_INIT`
(the constants and props already are: `ffq`, `ffo`) and the rest (the path,
the words, the music's and the effects' maps, `FLIP` after the modules have
copied it) read through ES by the routines that are moving out anyway. That
is the split that buys 10KB or more, and it is a pass of its own.

## 42. The play clocks stand in a hold; a new game forgets the old clock (E10)

**The model's rule** (`sim/ffsim.py rules`, 2026-12-22): on a step whose
state - as the rules find it, after the step's physics - is `ST_HOLE` or
`ST_WORM`, `mode_t`, `save_t` and `skill_t` lose nothing; `tilt_m` still
counts. The holds are their clips' length (`HOLE_HOLD` 3.0 s, `WORM_HOLD`
2.5 s; constants, read from the table file).

**In the engine the four clocks are owed, not counted** (`ffrules.inc`), and
the rule is three facts and no test in the usual step:

- **The capture's step** is an event's (`EV_HOLE`, `EV_WORM`), so it runs
  the rules in full. Every step owed before it is paid to all four; its own
  is paid to `tilt_m` alone (`ffp_rules_all`'s first lines: CX the play
  clocks' steps, DX the tilt's).
- **A hold's step** does not come through `ffp_rules` at all
  (`ffp_step.held`: the state after `ffp_held` is still the hole or a
  wormhole) but through `ffp_rules_hold`: `[ffp_tleft]` does not move, so
  nothing is owed to anybody, and `tilt_m` is counted as it goes. An event
  in a hold (a spinner still turning) or a flipper's press (the lanes' turn)
  runs the rules with nothing owed.
- **The release's step** is an event's too (`EV_EJECT`; `EV_SERVE` for a
  ball locked) and by then the state is `ST_PLAY`: it is the first step
  owed. A game cannot end in a hold: only a drain ends it.

So whoever reads a clock as "what is stored less what is owed" - the
display's seconds and its bar (`ffe_msecs`), the ball saver's lamp, the
skill shot's - reads one that stands still through a hold, with no change
to any of them. The usual step costs what it did; an event's step costs
four instructions more (the state's test); a hold's step is a compare and
a decrement.

**A new game** (`ffe_newgame`: R or Enter with the game over). The model's
step clock starts again from 0, and what the engine kept as "until step N"
of the old clock stood for thousands of steps: a lamp's flash (`[ffe_fl]` -
a bumper's lamp lit and a stand-up's dark until next struck, which is what
`sim/ffui.js` had and `web_check.js` found). Now: every flash off
(`[ffe_flon]`, `[ffe_flact]`), every struck prop's count spent
(`[ffe_pt]`), the message, the clip showing and the clip waiting forgotten
(the module is told to stop it), the event's own song forgotten, and the
props' walk made full, so every sprite's pose is judged against the reset
state - on the CGA and the Hercules the picture still holds the old
game's. Looked at and right as they were: the blink (`ffe_props` restarts
it from "far behind"), the wheel's queue (it ages in images), the message's
and the status page's clocks (frames), the keys' edges. **A new ball**
invalidates nothing: the clock runs on across it, and the model keeps
`spin_a`, the moon, the drops and the lanes.

**A spinner at rest hangs face on** (`ffe_spinp`: pose 0 while `spin_v` is
0; the record's rule since the table's ninth pass). The model keeps
`spin_a` where it stopped, and a vane left edge-on until next struck read
as a prop in the wrong state.

## 43. A clip is the model's clock's, and the camera frames a display by the owner's rule (E10)

`sim/CLIPS-RULE.md` is the rule, written from the page (`sim/ffui.js`) for
the engine to port; this section says where each part of it is. It
REPLACES section 30 and the clip's paragraphs of section 15: a clip no
longer waits for the camera, the camera no longer goes to a framing for it,
and the module's own clock is not used.

**Which clip** (`ffe_sfxev`, `ffe_clipreq`). Each event's clip is the
table's (`FFW_EV`); of two asked for in one step the one the rule's table
puts first is kept (`ffe_cliprk`, by `FFCL_*`: singular, jackpot, lock,
blackhol, wormhole, launch, tilt). With the state as that step left it: if
no ball moves it is to start and that step is its first; if one moves it is
dropped - but `tilt`, which waits for the drain.

**No ball moves** (`ffe_held`, the page's `ballHeld`): the state is not
`ST_PLAY`, or the ball lies at rest in the plunger lane by the model's own
test (the gate open, y > rest_y - `PL_REST`, |vy| < 64). The region and the
gate alone, which is what it was, stayed true while a plunged ball climbed
the lane.

**Start, stop, end** (`ffe_display`, once an image): a clip asked for is
started in the image of its step; one that waited starts when no ball
moves; a ball that moves stops it (the words show again); outside a timed
hold it ends when its last frame has had its twelfth of a second; in the
hole or a wormhole its last frame stays until the ball is let go. A
message's three seconds do not run while a clip shows.

**The frame shown is `floor((t - t0) x 12 / RATE)`**, the model's step
clock (`[ffe_clipt0]`, `[ffe_clipk]`). `FFV_DSHOW` takes in CX how many of
the clip's frames are to have been decoded and the module decodes on to
that (`ffvdisp.inc ffv_dfront`); `FFV_DCLIP` answers the clip's frames (0
when the card has not got it: the Hercules's `tilt`). `ffdmd.inc`'s own
clock (`fd_tick`) counted the calls made of it: a frame that made none - a
long image on the VGA - left the clip a frame behind a hold that is now
exactly its length. `tools/fftable.py` refuses a clip that is not twelve
frames a second.

**The camera** (`ffe_cliptgt`, the page's `clipTarget`; `ffe_camera`'s
first lines, its `moveCameraTo`). While a clip shows - or is about to, in
the image of its step - and the state is a timed hold:

- places: a wormhole's exit; the hole; for a lock the hole and the plunger,
  until a second of the hold is left, when the ordinary camera takes the
  view to the plunger's framing (and a held ball that is far is CHASED:
  `ffe_camera`'s `.g3`, the page's `moveCameraGoal`);
- **a display is shown with its frame** (the owner: at the dots' own edge
  the panel "looks cut off even though it isn't"): whole in view is
  `cam <= y0 - ART` and `cam + VIEW >= y1 + ART`. `FFP_DISP`, `FFP_DLINES`
  and `FFP_ART` are the card's record's - two new words, so `FF_ABI` is 4 -
  and `ART` is the rule's 6 lines on the VGA and the CGA and 12 on the
  Hercules (9.4 there; three whole scroll rows);
- a display whole in view and a place in view, `FFP_SHOW` inside: no move;
- else the nearest line that has a display whole in view and a place
  `FFP_KEEP` inside - `lo = max(top, y1 + ART - VIEW, p - VIEW + KEEP + 1)`,
  `hi = min(bottom, y0 - ART, p - KEEP)`, each brought to a whole scroll row
  - at the chase speed, the last step whatever is left, not against the
  camera's last move inside `FFPC_TURN`; the goal is that line.

In any other state (the plunger lane, a ball lost) the ordinary camera
holds the bottom framing. The rule holds nothing from image to image, and
is one compare an image when no clip shows.

**As the page's code has it, which is not quite the rule's table:** coming
UP to wormhole A's exit (line 119 here) the view stops at the first line
where the upper display is whole in view and the exit is `SHOW` inside,
because "a display already whole in view means no move" is asked every
image; the table's 92 (`hi`) is not reached unless a step lands on it, by
the page either. From there the ball comes out a few lines down the view
and the ordinary camera moves at once.

*(Section 49: it is ported, and this paragraph and the next are replaced.)*

**The ordinary camera is still the goal-and-framing one** (section 8.4).
The owner chose the page's DEAD ZONE camera on 2026-12-22
(`sim/CAMERA.md`); it is not ported - this round had no room to do it well
- and the clip's camera above does not depend on which of the two follows
the ball.

**The CGA's view going up** was held to 4 lines an image by the rule for a
ball near the new view's top (section 7). A held ball has no box for the
rows after the sync to race, so the rule is a drawn ball's only.

**The display's budget in a frame no ball moves in** (`ffe_display`,
`[ffe_dheld]`): a quarter of the card's reserve. The reserve is the compose,
the ball's write and the pose copies at their 95th centile, and none is
coming. Measured on the VGA with the ball at rest in the lane, where
`launch` plays and HOLD SPACE is read: the model's steps 36.6k clocks an
image (a ball lying on the plunger is a contact every step), 60k of the
frame idle, and the display given 2k - ten units, where a line of words is
120 (section 48). With the quarter it is given 212. In a hold the whole
reserve let the Hercules write 30% of a display an image, and a wormhole's
last frame was half written when its hold ended.

**Checked** (`tests/flipper/ffe7.py --only clips`, the table's own holds,
the model's own captures; the view brought to rest first by the camera's
own rules): the hole from its framing, the Gravity Shift jackpot from the
framing below, each wormhole, and a lock - 29 checks a card. On every card
the clip starts in the image of the capture; its last frame is on the glass
(decoded, no row of it waiting, a display in the view) before the ball is
let go; a display is whole in view on every image the camera stands; the
place the ball comes out is in view, `SHOW` inside, when it does; a
jackpot's clip stays on its last frame for the rest of the hold; for a lock
the view stands by the hole until a second is left, is on the plunger when
the ball is served, and `launch` then plays on the lower display to its end
and the words come back; the mode's clock, seconds and bar stand through a
hold. Section 47 has the counts.

## 44. The played check judges each prop on its own (E10)

Section 40's CGA mismatch - the right spinner (sprite 33, FAST) "in a pose
the check does not allow", one or two images in a run, some runs - is THE
CHECK's. `ffe2.py --played` allowed an image to show every prop as the
state before has it, or EVERY prop as the next image has it (the wheel
commits a refresh early). But the wheel takes its candidates a class at a
time: a spinner struck starts to turn and its lamp lights in the same
image; the spinner is FAST and is committed in that image's wait, the lamp
is SLOW and may wait two more. The glass then holds the spinner as the
next image has it and the lamp as this one does, which is neither of the
two pictures the check made - and the pixels that differ from the first are
the spinner's, which is how it was read as the spinner's fault. The module
agreed with the engine throughout (`[1, 1, 0, 0]`: the pose set and on the
glass). The check now tries each changed prop alone and keeps it where it
makes the capture righter; what is wrong after that is wrong. It prints how
many images needed it. The CGA is where it shows because a lamp is a pose
there and the wheel is busiest (61 commits in 768 frames against the
Hercules's 18); the VGA's lamps are the palette's.

## 45. The mood was owed as a lamp: the green hole (E10, VGA)

Seen in `build/flipper/e8-vga-jackpot.png`: the black hole's centre solid
green and a green frame round the display. Neither is art, and neither is
the jackpot's lamp (entries 182 and 183; the flash row's `80h | 43` is
masked before it indexes anything). **`FFV_SHOW` owed every sprite of no
width to the palette as a lamp, and the MOOD is one** (`FFJF_W` 0, `FFJF_H`
0FFFFh; its X and Y are a first colour and a count, 0 and 64): at the
first palette window `ffv_lamps` wrote DAC entries 0 and 64 from six bytes
of the `FLIP` chunk's head - entry 0 got (0, the chunk's length's low
byte, its high byte), green for this table. The hole's centre and the
displays' frames are index 0. It stood from the first frame until the
first Lights Out, whose end writes the table's 64 colours back, which is
why only some pictures had it. `FFV_SHOW` leaves the mood out now.

## 46. The strike's compose: the new box alone (E10, VGA)

*(Section 89: the glass under the old ball is not read, and the threshold is another.)*

Section 36's next cut, built. When the ball's old and new boxes meet and
their union is HALF A BOX MORE than the new box (by area, two byte
multiplies), `ffv_v_ballc` does not copy the union (`.split`):

- the old box's save area is brought to the new pose where a flipper
  changes under it (`ffv_ppatch`, as a restore does);
- the glass under the new box goes to the new box's save area, and the part
  of it the old ball is on is taken from the old box's save area instead
  (one small copy: the meeting of the two);
- that is patched, copied to the compose buffer, and the planes written;
- `FFV_BALLW`'s list is the new box and the old box's own strips beside it
  - above, left, right, below, each from the old box's save area - top one
  first. `ffv_w` holds five copies.

No address is written twice and no union is copied: three copies of a box,
the meeting and the strips, where the union's way is two of the union and
two of a box. Under the threshold the union stays (a ball that crawls: its
union is hardly more than a box, and one copy back beats a box and two
strips).

**The ring cards do not have this cut to make.** *(Section 90.4 is what their compose got.)* There a box is composed
in RAM from the picture and written to the ring once; nothing is copied
out of video memory and back, so the union is one write of its area, not
two copies of it. Written apart when they meet, the two boxes would save
the union's surplus once, in `rep movsw` at 18 clocks a byte, against a
second box's set-up: not built, not measured.

## 47. Measured with E10 in (2026-12-22)

MartyPC; everything on; the VGA's figures are floors. One run each, after
the last change, unless said. **The replayed game is not the one sections
24 to 40 replayed**: the model's holds are longer and its play clocks stop
in them, so the autoplayer's games run differently, and a count here is
not a like-for-like against a count there.

- **The model's trace** (`ffe2.py`, after the last change): 60,000 steps a
  card, every one of the 17 values the same on all three - with the holds
  three seconds long and the play clocks stopped in them (section 42).
- **The played game against the picture** (`ffe2.py --played`, 359 images a
  card, flippers worked every 20): 0 wrong at half refresh on all three,
  with 162, 278 and 259 images judging a display. Six more runs on the CGA
  with the check's new rule: 0 wrong in each, and two of the six had 2
  images that showed some props as the next image has them and others not
  (section 44's case, which was the "wrong spinner"). At every refresh,
  which does not ship: VGA 1 image wrong (8 pixels), Hercules 3 (the ball
  climbing the plunger's lane, up to 440 pixels; 89 retraces missed in that
  run) - seen, not looked into.
- **The replayed frame** (`ffe2.py --frames`, 768 frames, half refresh),
  retraces missed: VGA 9 and 6 (two runs; a third lost a batch of its
  script - 512 frames, the camera's log garbage - and is not counted), CGA
  7, Hercules 8. Sections 34 and 40 had 6, 4 or 5, and 7: the CGA's and one
  VGA run are over them. The late frames are four struck steps' frames, as
  before (the model's steps 53k to 77k, the compose 25k to 31k, the ball's
  write 12k to 16k on the VGA) and a few that waited a refresh too long
  with little work in them (idle 130k); none of the listed misses is a
  frame no ball moves in.
- **The VGA's compose** with section 46's cut: 12.0k to 14.2k / 22.7k /
  28.7k clocks an image (mean / 95th / worst; section 36: 15.7k / 23.5k /
  29.0k); the ball's write 2.6k to 3.1k / 6.0k to 7.6k / 16.9k to 18.0k.
  **The late count did not move:** a four-strike frame's compose is not a
  union's - the ball on a flipper hardly moves, and its 25k to 31k is the
  planes and the flipper's pose patched under the box.
- **Clips and the camera** (`ffe7.py --only clips`): 29 checks a card, none
  failed. Images of a clip shown with no display whole in view (its frame
  with it), worst case: VGA the hole 5, a wormhole 6, a lock 6 (the page:
  6, 7, 10, at the same 35 a second); Hercules 8, 7, 7 of 75, 62 and 75
  images; CGA 17, 21, 18 of 90, 75 and 90 - its view moves 8 lines an
  image (the ring's slack), a third of the VGA's chase.
- **The music by state, the DAC and a new game** (`ffe7.py`): 71 checks on
  the VGA (ten of them the DAC's entries 0 to 95 read at ten states), 63 on
  the CGA, 61 on the Hercules: none failed. **The words** (section 48): the
  dots and the glass right on all three; the starved part held rows back
  on 0, 0 and 3 images of 350 - less than it was written to, so it is not
  the proof of section 48 it was meant to be, and the rule stands on
  `fd_write`'s code.
- **The scripted path** (`ffe1.py`): 239 images a rate a card and the fine
  scroll on the ring cards, none wrong. **Launch to the first frame** with
  the table before the package on the disk: VGA 19.3 s (12.8 s in 11 reads), CGA 12.6 s (7.2 s in 7), Hercules 16.2 s
  (9.3 s in 7) - section 33 had 19.0, 12.9 and 16.1: the order moved
  nothing a launch can feel.

**Memory and the disk.**

| | section 40 | now |
|---|---|---|
| the engine part | 47,838 | 48,508 |
| the VGA's module | 15,596 | 16,310 |
| the CGA's, the Hercules's | 13,920, 15,254 | 14,158, 15,492 |
| the spine, the load module | 10,044, 441 | the same |
| `EVENTHZN.FFT` | 286,543 bytes, 280 clusters | 284,497, 278 |
| `FLIPPER.O88` | 37,291 bytes, 37 clusters | 38,604, 38 |
| the 360KB game disk, of 354 clusters | 318 | 317 |

No claim moved: the clips' blob is 1,317 bytes smaller unpacked (the
wormhole's six frames) inside the same claim.

## 48. A line of the display is written whole (E10)

*(Section 51: the bounded wait below never came back to 0, and the check below starved nothing; both are put right there.)*

**Seen** in the owner's screenshot from 86Box: under the score, `TAE' nOLE
IS OrEn` where THE HOLE IS OPEN belonged, with SHOOT THE HOLE clean under
it. Read dot by dot it is two texts: dot rows 10 and 11 of the line are
`BALL 1 LOCK 0 X1` - the status page, which takes turns with the objective
- and rows 12 to 14 are THE HOLE IS OPEN. No row was lost and nothing was
written wrong: **the display's writer gave a frame what it had room for, a
dot row or two, top down, and a line of words is five.** While frames have
room the mixture lasts an image or two. The ball in the picture lay on a
raised flipper, which is a strike every step: those frames give the display
nothing, and the line stood half written for as long as the ball was held.
The played check did not see it: it judges the glass against the canvas
only when no row is waiting.

**Now** (`ffdmd.inc fd_write` with `FD_GROUPS`; the tables are
`ffvdisp.inc`'s `ffv_dgs` and `ffv_dge`): the canvas's rows are in groups -
the score's seven, each line of words' five, every other row alone (rows:
section 107) - and **a group's dirty rows are written together or not at
all**. A group is taken only when what is left of the budget covers it (the
first of a call too: one row could go whatever it cost, a line is 30k
clocks on the VGA); one that does not fit waits whole, the groups after it
are still tried, and the next call begins at the first that waited. So
under a held ball the display keeps the OLD words, whole. **A wait is
bounded**: after half a second of calls that had some budget and wrote
nothing, the first waiting group goes whatever it costs - one frame may run
over. A frame with no budget at all is not a call and forces nothing. A
clip's rows go by the same groups.

What it costs: a line needs 120 units in one frame (7,680 PIT counts on the
VGA and the CGA, twice that on the Hercules, whose unit is 512 clocks). A
quiet frame of play has that; a frame with a strike has not, and the words
then change a frame or a few later than their first rows used to. The
quarter reserve of section 43 is what makes it fit where no ball moves.

**Checked** (`ffe7.py --only words`, every card): with the ball at rest in
the lane the words are changed five times while the reserve is raised until
a frame has room for less than a line, then for a unit, for a second each:
at every image each group's rows are all waiting or all written. A second
after the display catches up, every dot of the three lines is what the
words compose to (the module's own copy of each line, drawn by
`tools/ffdmd.py`'s fonts) and the glass is the canvas.

## 49. The camera is the owner's DEAD ZONE (E11)

The owner played five cameras in the browser build and chose this one
("what feels natural", not the least movement). `sim/CAMERA.md` is the
rule, written from `sim/ffui.js moveCamera` (its mode 1) and `moveCameraTo`;
`ffe_camera` is that rule ported line for line, and the goal-and-framing
camera of section 8.4 is out of the engine with every constant only it
used (the framings, `FAR`, `EDGE2`, `AGAINST`, the look-ahead). It REPLACES
section 8.4, the CGA's paragraphs of section 7, the Hercules's chase of
section 24 and the last paragraphs of section 43. The clip's camera
(`ffe_cliptgt`, section 43) is as it was and still runs first.

**The rule, in card lines** (`FFC_DESC`: `FFP_*`, and `FFPC_*` for the
speeds at each ball rate; `FF_ABI` is 5). Once an image:

1. a clip's camera first: the view goes to its line by THE MOVE and nothing
   else runs;
2. the line is the ball's - or, for a ball held, the line it will next
   appear on (`ffe_play`: a wormhole's exit; the plunger for a ball lost,
   or locked);
3. no ball in play: the nearest line that puts that line in the ZONE
   (`FFP_ZT` to `FFP_ZB`, the view's middle half), on a whole row and
   inside top..bottom, by THE MOVE - the card's top speed that way
   (`FFPC_UP`, `FFPC_DN`), the last step whatever is left, none against the
   camera's last move inside `FFPC_TURN` images;
4. a ball in play, in the zone: nothing;
5. outside it by d: nothing under the first speed; else the largest of the
   four speeds (`FFPC_S`) not over the ball's own, rounded up - one faster
   if the ball is faster than that - and then the next slower until it is
   not past the zone's edge;
6. within `FFP_NEAR` of the view's top or foot: the fourth speed toward it;
7. THE CHASE: a ball faster than `FFPC_FASTU` within `FFP_EDGEU` lines of
   the top (`FASTD`, `EDGED` of the foot): the top speed that way;
8. a step against the camera's last move inside TURN is dropped - unless 6
   or 7 made it and the ball goes that way faster than `FFPC_TV`;
9. kept inside top..bottom; a ball more than `FFP_CUT` lines outside the
   view was MOVED, and the view is centred on it.

And one thing the rule has not, which is the ring's (section 7): an upward
step past the slack with the ball within `FFP_TOPG` of the new view's top
is the slack's (`FFP_SLACK`).

**The ball's speed is the model's own, as the page reads it**: |vy| x the
image's steps x the card's lines a unit (`FFP_YK`), in 1/256 line an image.
The old camera used the lines the ball had moved, which lags a bounce by an
image; the scripted path has no model and still does. "Inside TURN" is
counted as the page counts it: `[ffe_since]` goes up once a call and is 0
at a move (the old test was one image longer).

**Each card's numbers** (`tools/fftable.py card_desc`, which says why at
each). A length is scaled to the card's lines; a speed to its lines AND its
frames (35, 30, 25 a second), in whole rows:

| | VGA (the rule's own) | CGA | Hercules |
|---|---|---|---|
| view, a row | 200 lines, 1 | **192 lines**, 2 | 312 lines, 4 |
| the zone | 50 to 150 | 48 to 144 | 78 to 234 |
| the screen's edge (`NEAR`) | 10 | 10 | 16 |
| the four speeds | 2, 4, 8, 16 | 2, 4, 8, 16 | 4, 8, 16, **28** |
| top speed up, down | 24, 24 | **16**, 24 | **28, 28** |
| the chase: a ball faster than | 16 | **12** rising; 16 falling | **24** |
| ...within this of the edge | 24 | **96** of the top; 24 of the foot | **156** (half the view) |
| a turn back: faster than (`TV`) | 4 | 4 | 8 |
| `TURN`, images | 12 | 10 | 9 |
| the cut | 40 lines out | none | none |
| at every refresh | 1, 2, 4, 8; 12 | 2, 2, 4, 8; 8 up, 12 down | 4, 4, 8, 16; 16 |

`TURN` is the rule's 12 frames as a time (0.34 s). At every refresh the
speeds are an image's - half - and `TURN` twice the images.

**The CGA shows 96 rows, 192 lines, centred in the mode's 200** (R6 = 96,
R7 = 110: what the Hercules's module already does with 78 rows of 87, and
`FFV_DONE` writes the mode's 100 and 112 back, because the three CGA modes
share their timings and whoever sets the next may not write them). The
ring is 8,192 bytes a bank and a row is 80: with 100 rows shown the slack
held 2 rows, two more went in after the sync, and the view moved 8 lines an
image. The model's ball is 23 lines an image at its fastest there and 17 to
19 off a flipper: at 8 lines an image its line was OUT OF THE VIEW on 1,585
of 32,515 images it was in play (the rule as `tests/flipper/ffcam.py` has
it, with a top speed of 8; starting the chase early took that to 1,338),
and at 12 with the chase begun from line 150 on 255. So four rows are
given up: the slack holds 6, the view gains 8 rows an image
going up (6 and the 2 after the sync, 4.2k clocks a row) - the rule's 16 -
and its chase, which cannot be had that way, is 16 begun early: a ball
rising faster than 12 lines an image in the view's upper half. Going down,
the rows the slack has no room for are the view's last and the beam is 60k
clocks from them: 12 rows, the rule's 24. **The owner played it and kept it**
(2026-12-22: "192 lines is fine"). The
picture is 4% shorter; the other ways found to keep the ball in view on
this card were a beam-timed write of rows between the last displayed line
and the sync (by the row's cost, 10 lines an image at most - not built,
and under 12 the ball still leaves the view) or blanking the view's foot
for a refresh while it chases (not built).

**The Hercules's top speed is 7 rows an image, 28 lines.** A row gained is
8.0k clocks (section 10), more when the picture is first brought up to date
for a sprite. The rule's 16 is 35 lines here, its chase 52, and the model's
fastest ball 43: no speed this card can pay for outruns the ball, so the
chase is the fourth speed begun early - a ball faster than 24 lines an
image in the half of the view it is heading out of. Eight rows were tried
first (section 50 has why they went).

**The cut is the VGA's alone.** A ring card would write its whole view (96
rows, 400k clocks; 78 rows, 620k): there a moved ball is gone after at the
fourth speed. Nothing in play moves a ball - a held ball's next place is
where the view already goes - and no run below made a cut.

**The fine scroll (S) has nothing to show now** (*at every refresh it has: 101.4*): every speed is whole rows
and the clip's lines are rows, so the view always stands on a row. The
module's R5 code and `ffe1.py`'s pass with it on are as they were.

**Checked.** `tests/flipper/ffcam.py` is the rule as a model, in card lines
from the same constants. `python3 tests/flipper/ffcam.py` runs it alone on
the model's autoplay (no emulator): 120,000 images a card over three
games' seeds - the ball's line out of the view on 0 images on the CGA and
the Hercules, and on the VGA 3 of 102,879 by 3 lines at most. THAT ONE IS
THE RULE'S OWN: a ball creeping up at under 4 lines a frame at the view's
top, inside TURN of a move down - step 8 drops the edge's step, and the
ball's centre is a few lines over the top until TURN is out. The page's
check (another robot) did not meet it; it is ported as written and
reported, not patched. `ffe2.py <card> --camera` replays a played game
through the guest's frame at half refresh, reads back what the guest's
camera was given on each image (the test build logs it: `ffe_tlogcam`) and
gives the model the same:

| 6,144 images a card | VGA | CGA | Hercules |
|---|---|---|---|
| the guest's top line is not the rule's | 0 | 0 | 0 |
| images with a clip's camera | 665 | 1,245 | 425 |
| a ball in play | 5,391 | 4,014 | 3,929 |
| ...its line out of the view | 2 (4 lines; the rule's, above) | 0 | 0 |
| the view moved | 2,350 | 2,243 | 1,772 |
| turned back inside TURN by step 8's exception | 27 | 16 | 24 |
| ...against the rule | 0 | 0 | 0 |
| moves over the card's top speed; cuts | 0; 0 | 0; 0 | 0; 0 |

The clip's camera hands over with no jump and no turn: the 2,335 images
with a clip's line are in those rows, and THE MOVE and the ball's steps
share `[ffe_cdir]` and `[ffe_since]`.

**The CGA's clip camera** (section 47 had 17, 21 and 18 images of a clip
with no display whole in view, of 90, 75 and 90): 6, 9 and 6 now, beside
the Hercules's 5, 8, 8 and the VGA's 4, 6, 6 (`ffe7.py --only clips`, 29
checks a card, none failed). Nothing was done for a held ball apart: the
slack is what limited the step, for any ball.

## 50. The late frames (E11)

Section 47 had 9 and 6 late frames of 768 on the VGA, 7 on the CGA and 8 on
the Hercules and did not know what the idle ones were. `ffe2.py --frames`
now lists a frame as late when its PRESENT came more than 2.5 refreshes
after the one before (what `[ffe_miss]` counts; it listed frames whose
start-to-start was long, which a long write after the present makes of a
frame that was on time), with what the frame before did after its own
present, and how the frame was paced: the clocks from the present to the
look that decides whether the first rise has passed, and both waits.

**What was found, and cut:**

- **The idle ones were two things.** Three a run were THE TEST'S: the
  first image after a script's hold was reckoned from a present seconds
  old (a count that had wrapped). A hold keeps the frame's clock now
  (`ffe_v_frame`'s `.thold`, the test build only), so every count below is
  the engine's. The rest were THE ENGINE'S, and a real fault
  (`ffe_vrmid`): the clock's base is the last present's sample, and a
  present found late - an interrupt's handler across the retrace's start -
  puts the next rise that much before a refresh of the base. A frame whose
  work ended in that stretch was told "not passed" with the card already
  in the retrace; `ffe_vr` waited that one out as "already begun" and took
  the next for the first. Measured: waits of 69k and 60k clocks in a VGA
  frame with 60k of work (the ball at rest on the plunger ends its work
  there frame after frame), 94k and 93k on the Hercules. Now a retrace
  already begun at the first wait IS the first rise, when half a refresh
  has gone since the present (so it is not the present's own on a machine
  that does a frame inside one).
- **A clip's frame was in nobody's budget** (`ffe_display`): `FFV_DSHOW`
  decodes a due frame before it writes, the budget was reckoned before the
  decode, and the frame ran 6k to 13k over (display 46k on the CGA, 58k on
  the VGA, with no ball moving). The module is asked for the frame alone
  first - a budget of nothing writes nothing - and the clock looked at
  after.
- **Every group that did not fit went "all the same"** from half a second
  into a game: `fd_write`'s count of hungry calls never came back to 0
  (section 51). A line of words is 30k clocks on the VGA.
- **The Hercules's eight rows.** With the rule's fourth speed at 32 lines
  every late frame of a run (10 to 12 of 768) had rows of 58k to 92k and
  the frame before's lines to the glass of 11k to 53k after its present,
  and nine of twelve were late by under 6k. Built and taken out: a step
  held to 6 rows in an image a flipper moved in, and the one after - it
  met 28 of 512 top-speed steps and the count did not move (the lines owed
  are props' and the display's as often as a flipper's). What is in: 7
  rows, the chase begun earlier (section 49).

**Measured after the last change** (MartyPC; half refresh, everything on,
768 frames; the VGA's figures are floors; the same replayed game as
section 47's):

| | late | what they are |
|---|---|---|
| VGA | **4** (3 and 5 in two runs while the cuts went in) | four struck steps: the model's steps 62k to 78k, the compose 27k to 29k, the frame before's write 12k to 20k and its sound 5k to 14k |
| CGA | **5** (4 and 4 in the two runs before) | four struck steps: 61k to 88k, the compose 26k to 38k, the frame before's write 6k to 42k |
| Hercules | **8** (5 in the run before section 52's change to the write's order, which moves no row) | the view's 7 rows, 56k to 92k, with the frame before's lines to the glass 24k to 50k |

Over 6,144 frames of the same game (`--camera`): VGA 39 (0.63%), CGA 24
(0.39%), Hercules 49 (0.80%); before these cuts, with the camera in, 61,
42 and 75. The count moves by a few from run to run of one build (the
Hercules's 5 and 8): the harness's keys and stops are not on the guest's
clock. The engine before this round, run today on the Hercules by the
same script: 8, one of them the test's. **Not cut**: the
four struck steps (section 24's list stands) and, on the Hercules, a row's
8k and three flippers' lines.

The worst frame, part by part (half refresh; clocks, mean / 95th / worst):
VGA - the model's steps 20.6k / 36.4k / 78.7k, the camera and the poses
6.2k / 18.4k / 30.1k, the display 9.2k / 36.7k / 79.5k, the compose 14.1k
/ 22.6k / 30.5k, the ball's write 3.1k / 8.1k / 20.0k, the sound 4.8k /
13.2k / 16.0k, of 136.2k. Hercules - the steps 23.0k / 38.7k / 83.5k, the
camera and the poses 7.7k / 19.0k / 29.9k, the rows 18.4k / 64.1k / 88.8k,
the display 9.3k / 33.2k / 58.4k, the compose 17.2k / 28.1k / 48.7k, the
ball's write with the sprites' lines 13.1k / 39.4k / 60.7k, the sound 6.5k
/ 13.6k / 20.3k, of 187.7k. CGA - the steps 22.0k / 36.4k / 88.2k, the
camera and the poses 7.6k / 19.7k / 34.1k, the rows before the wait 8.4k /
27.8k / 60.5k and after the sync 0.9k / 8.0k / 10.8k, the display 7.8k /
27.1k / 50.5k, the compose 12.6k / 24.1k / 38.3k, the ball's write with
the sprites' lines 8.7k / 27.3k / 46.9k, the sound 4.6k / 12.2k / 16.6k,
of 159.3k. (A display of 50k to 79k in a frame is one no ball moves in,
which has the room. The CGA's worst rows before a wait, 60k, are more than
its six rows' 25k: not looked into - the picture brought up to date for
sprites, `ffv_fresh`, is in that span.)

## 51. The display's bounded wait, and a test that starves it (E11)

**`fd_write`'s hungry count never came back to 0** (`ffdmd.inc`, with
`FD_GROUPS`). Its last lines were `sub al, [fd_nd]` / `xor ah, ah` / `jz
.hungry`: the XOR set the zero flag, so EVERY call counted as one that
wrote nothing and `[fd_starve]` only rose. Half a second into a game it
was past `[fd_gfps] / 2` for good, and from then on the first group of
every call that did not fit went "whatever it costs" - section 48's rule
held for half a second a game, and a frame with room for a row was given a
line (30k clocks on the VGA). It is `mov ah, 0` now. This is why section
47's starved phase "held rows back on 0, 0 and 3 images of 350".

**The check bites now** (`ffe7.py --only words`). The ball is cradled on a
raised flipper, as in the owner's screenshot: the left flipper is held up
and the ball put where the MODEL comes to rest on it (the host runs
`ffsim` for 1,200 steps with the key down; the guest's ball is then within
two units of it). The objective is changed five times (the lock's, the
hole's, the ramp's) and the status page made to take its turn, with the
reserve lowered so that a frame of the cradle has room for a row or two
and not a line. On EVERY image each group's lines ON THE GLASS - the
emulator's finished frame, not the module's flags - are the lines of ONE
of the canvases the module has held. A group being written can be caught
part way down by the one refresh it is written in; a group that is a
mixture on two images running, or while rows of it still wait, fails.

| 240 images a card | VGA | CGA | Hercules |
|---|---|---|---|
| the display given less than a line | 39 | 240 | 240 |
| rows waiting | 42 | 167 | 231 |
| texts shown | 11 | 10 | 10 |
| a line part written | 0 | 0 | 0 |
| caught in its own refresh | 10 | 0 | 0 |

(The VGA's cradle leaves a frame more room - its figures are floors.)
**Broken on purpose, once**: with `%define FD_GROUPS` taken out of
`ffvdisp.inc` the CGA's run failed - "rows of it waiting and rows written"
from the second image, a mixture on the glass with rows waiting, 72
captures - and passed again with it back. Before the fix above the same
run had rows waiting on 1 image of 240.

## 52. The ball before sprites that begin below it (E11, CGA and Hercules)

**Found** at every refresh (section 47's "ball climbing the plunger's
lane, up to 440 pixels"): `FFV_BALLW` wrote everything owed to the glass
before the ball's box, because the box holds their new lines under it
where they meet. Three flippers' lines are 26k to 48k clocks on the
Hercules, the beam reaches line 124 of the view 41k after the sync, and a
ball above the flippers was written behind the beam: the old ball stood a
refresh under the new view. At half refresh the second refresh puts it
right and no check sees it; a player does, as the ball a refresh behind
whenever the flippers move.

**Now** (`ff6845.inc ffv_clear`): when EVERYTHING owed - each sprite's
box, the display's rows - begins below the ball's boxes, the ball goes
first, as the beam comes to it. Anything owed that has a line in a box or
begins above it goes first, as before.

**At every refresh** (the setting for faster machines; `ffe2.py --played`,
359 images): the Hercules had 2 or 3 wrong images, all the ball's box in
the lane; after this 0, and in the last run 1 image with 1 pixel of a
sprite at the view's top (92 retraces missed in that run). The CGA 0. The
VGA 0 in the last run and 1 or 2 in two earlier runs of this round's
engine: a sprite's lines in the view's top 8 lines (66 pixels) and the
ball's box (127) in frames that were late (156 to 166 retraces missed of
359 - the 8088 does not hold this setting). Those are writes behind the
beam in late frames, and the VGA's module is not changed.

## 53. Measured with E11 in (2026-12-22)

MartyPC; everything on; the VGA's figures are floors; one run each after
the last change to what the run reads, unless said.

- **The model's trace** (`ffe2.py`): 60,000 steps a card, every one of the
  17 values the same on all three.
- **The camera** (`ffe2.py --camera`): section 49's table.
- **The played game against the picture** (`ffe2.py --played`, 359 images
  a rate a card): 0 wrong at half refresh on all three (2, 5 and 23
  retraces missed with all three flippers worked every 20 images; the
  engine before this round missed 31 on the Hercules in the same check).
  Every refresh: section 52.
- **The scripted path** (`ffe1.py`): 239 images a rate a card and the fine
  scroll on the ring cards, none wrong; no retrace missed. Launch to the
  first frame 19.3 s, 12.5 s and 16.2 s, as section 47.
- **Late frames**: section 50. **Clips**: 29 checks a card, none failed;
  section 49 has the CGA's images. **Music, the DAC, a new game**
  (`ffe7.py`): 71, 63 and 61 checks, none failed. **The words**: section
  51.

| | section 47 | now |
|---|---|---|
| the engine part | 48,508 | 48,512 |
| the VGA's module | 16,310 | the same |
| the CGA's, the Hercules's | 14,158, 15,492 | 14,290, 15,598 |
| the spine, the load module | 10,044, 441 | the same |
| `EVENTHZN.FFT` | 284,497 bytes, 278 clusters | the same |
| `FLIPPER.O88` | 38,604 bytes, 38 clusters | 38,747, 38 |
| the 360KB game disk, of 354 clusters | 317 | 317 |

No claim moved. The card's record is 98 bytes (94).

## 54. What runs on a clock never stops (E12)

The owner, playing the VGA: *"The palette swap animation is pausing
sometimes for 1/3rd to 1/2 a second - usually when I'm at the top of the
screen and hitting the bumpers up there... it 'freezes up' the whole
table."* `tests/flipper/ffe8.py` is the measurement, and now the check: a
played game replayed through the real frame, then a ball cradled on a raised
flipper, the guest stopped at the end of every image and the glass read -
each cycle's place (the module's, and the DAC's own entry at the cycle's
base, which must agree), the lamps whose colours are owed, each sprite's
pose on the glass against the pose worked out for it, the blink against the
step clock, and every call of the sound's frame.

**Measured before** (MartyPC; the VGA; a frame is 28.5 ms; two runs):

| | the replayed game, 768 images | the cradle, 96 images |
|---|---|---|
| a cycle's longest wait (it is due every 3 images, the sixth every 6) | **17 to 26 images, 483 to 742 ms** | 7 to 19 images, 200 to 543 ms |
| steps the time asked for and the cycle did not make | 4 to 10 of each cycle's 124 to 253 | **6 to 17 of 13 to 32** |
| a lamp's colours owed to the DAC, images running | 13, 14 | 0 |
| the blink's longest turn (23 steps is on time; 30 is an image late) | 32 steps | 32, 36 |

The stall is one stretch: images 180 to 200, the ball going round the top
arch after its launch, at lines 10 to 35 of a view standing at line 0.
CGA: the blink's longest turn 28 steps (20 is on time, 27 an image late),
nothing else. Hercules: nothing.

**The cause is three holds that each say "the next window" and get none.**

1. **A box at the view's top** (`FFR_ROW0`: the ball's box, or a sprite
   due, within 24 lines of it) is written first, to lead the beam, and the
   palette was held whole for "the next window" - the first rise of the two
   an image has. A played image's work ends 66k to 104k clocks after its
   present and that rise is at 68k: **the window is behind it on every
   image**. So for as long as the ball stayed at the top of the screen - the
   top lanes and the arch, or a ball outrunning the camera upward - no cycle
   stepped and no lamp changed colour.
2. **A long image** held the cycles for the next window; a ball cradled on
   a flipper is a strike every step and every other image is long, so the
   cycles lost a fifth to a half of their steps for as long as it was held.
3. **The cycles were counted in images**: a cycle due twice while held had
   one bit to say so, and an image that took three refreshes still counted
   one. Every hold and every late frame slowed the animation for good.

The props' walk had the same shape (a long image skipped it, and the next
long image skipped it again): that is the blink's late turns, on all three
cards. So had the display's words on the VGA, the pole's turn and the
Shifts' sample: everything section 24 lets "wait an image".

**What changed.**

- **A cycle is TIME's** (`ffvga.asm`). `[ffv_now]` is a clock in refreshes;
  `FFV_PAL`'s tick is told in CL how many have gone since the last one
  (`ffeng.asm ffe_palt`: this present's rise against the last frame's, the
  pair `ffe_period` keeps, to the nearest refresh - 2 on time, 3 for a late
  frame, 6 at most); each cycle has the time its next step is due
  (`[ffv_cnext]`, set from the table's spread) and is stepped once for every
  period that is behind the clock. A rotation by two places is the same DAC
  writes as a rotation by one, so catching up costs nothing.
- **A step waits one window at most.** A cycle due since this tick may
  still wait - for the window's budget, or because the image is long
  (`FFVP_LONG`) - but one that was due at an earlier tick goes first,
  whatever is asked and whatever the budget has left.
- **At the view's top the palette follows the box in the same window**
  (`ffe_v_frame`): `FFV_BALLW`, then `FFV_PAL`, interrupts still off.
- **The owed lamps are a list** (`ffv_ll`, `ffv_lowe`). `ffv_lamps` walked
  every sprite's flag: 6k clocks of each window a lamp changed in, where the
  window is 7.4k - so the palette ran into the picture on 120 images of 768
  before any of this, and the ball's box was written that much later.
- **The blink has its own look in a long image** (`ffe_props`,
  `[ffe_lonly]`): a turn that was due an image ago is made, with the wanted
  shot's lamps as the last walk listed them, and nothing else is looked at.
- **No more than three images running are called long** (`ffe_play`,
  `FFE_LMAX`, `[ffe_lrun]`): the fourth is not, whatever its steps took. So
  what section 24 puts off and no clock drives - the props' walk, the pole's
  turn, the VGA display's look, the Shifts' sample - waits three images at
  most and not for ever; and a full walk that late frames have put off three
  images running is made in the fourth (`[ffe_wput]`).

`FF_ABI` is 6: `FFV_PAL` takes a register it did not.

**The first build of this starved the VGA's display, and `ffe7.py --only
words` said so.** With the cycles no longer skipped, every image of the
cradle was long on the VGA (100 of 100; 48 of 99 before - a long image had
been leaving the next one room by what it skipped, which is all that had
kept them apart), and the VGA's display, which a long image does not look
at, was looked at on none: one text in 240 images. That is the owner's
fault with another face, and it is what the run's bound is for. (It also
says what a VGA slower than MartyPC's does to the tree before: there every
image of a cradle is long without any help, and nothing section 24 puts off
ever happens.) **Why three and not one:** with "the image after a long one
is never long" the played check's stress - all three flippers worked every
20 images - missed 13 and 28 retraces of 359 on the CGA and the Hercules,
where the tree before misses 5 and 21: every second long image was doing a
whole image's deferred work. The clocks do not need it (the cycles and the
blink are brought up to time on their own), and what is left can wait a
tenth of a second.

**`ffe7.py`'s words check had a blind spot, found the same way.** It holds
every line on the glass to "one of the canvases the module has held", and
it did not record the canvases held during the 24 images in which it
measures the room. The status page takes its turn four seconds after the
words last changed - about then - and the engine counts those seconds in
images that are not long, so which image it falls in moves with anything
that changes which images are long. When it fell inside the 24 a line of it
stood on the glass at the first judged image, whole, and was called a
mixture: three failures at the first change, on the CGA with one build and
on the Hercules with the next, 18 to 20 "captures". The 24 are recorded
now; all three cards pass, with 0 to 3 captures.

**Measured after** (the same check, all three cards, two runs of the last
build): all 52 lines hold. A cycle's longest wait is 4 images (114 to 145
ms) and the sixth's 7 (199 to 215 ms) - its period and one image, in the
replay and in the cradle - and no step the time asked for is missing; no
lamp's colours
are owed for two images running; the blink's longest turn is 28 steps on the
VGA, 24 on the CGA, 20 on the Hercules; a sprite in the view is behind its
pose 1, 2 and 4 images at most for FAST, SLOW and AMBIENT, which is each
class's own wait. The check run on the tree before the change says NO 28
times of the 52.

**The sound was never the fault.** `fs_frame` is called once for every
frame presented - 765 of 765 in the replay and every one of the cradle's, on
each card - and its clock is the period it is handed, so a late frame's
sub-ticks are made up at the next call. The longest gap between two calls
is a late frame's three refreshes: 203k to 211k clocks (43 to 44 ms) on the
VGA, 267k (56 ms) on the CGA, 310k to 322k (65 to 68 ms) on the Hercules.

**What it costs, and what was given up.**

| VGA, clocks a frame (`ffe2.py --frames`) | before | after |
|---|---|---|
| the palette: mean / 95th / worst | 4,282 / 10,126 / 13,871 | 3,980 / 5,453 / 7,981 |
| images whose palette ended after the blank (7.4k clocks from the rise) | 120 of 768 | 39 of 768 |

A window with cycles alone is about 500 clocks dearer than it was (the scan
of six times, the step's own arithmetic) and a window with a lamp 6k
cheaper. **Given up: in an image with a box at the view's top - 36 of
768 - the palette's writes come after the box's, so they end 8.5k to 12.4k
clocks after the rise in 28 of them (the beam on the view's first 4 to 16
lines), and 15k to 25k in the eight where a flipper's copy led (line 58 at
the worst).** A cycle's or a lamp's colour that changes there shows a
refresh late on the lines above the beam, which nobody will see; a DAC that
sparkles when it is written mid-scan will sparkle there. Before, those images wrote no palette
at all, which is the fault. The palette first would put that risk on the
ball instead (a torn box at the view's top on a card whose memory is slower
than MartyPC's), and was not taken.

**Late frames** (`ffe2.py --frames`, half refresh, 768 frames, the tree
before run three times and the last build twice): VGA 4, 4, 3 before and 4,
4 after; CGA 4, 5, 5 and 4, 4; Hercules 7, 8, 5 and 8, 8. No change is
shown. The played check's stress (`--played`, 359 images, flippers every
20): 2, 5 and 21 retraces missed before, 2, 6 and 22 after, none wrong.

| | section 53 | now |
|---|---|---|
| the engine part | 48,512 | 48,646 |
| the VGA's module | 16,310 | 16,536 |
| the CGA's, the Hercules's, the spine, the load module | | the same |
| `FLIPPER.O88` | 38,747 bytes, 38 clusters | 38,987, **39** |
| the 360KB game disk, of 354 clusters | 317 | 318 |

Not done then: nothing here was run on a real VGA or in 86Box, where the owner
saw it (86Box's machines are 97.7); MartyPC's VGA charges no wait states, so there a played image's work
ends later still and the first rise is further behind it. The CGA and the
Hercules have no palette; their share of this is the walk. (The display's
status page took its turn by a count of images that are not long
until section 55.) (The occlusion study's prototype stood
here behind a define, `FF_OCC`; section 60 is what was built from it, and
the define is gone.)

## 55. Both displays say what the game wants (E13)

The owner, playing the VGA in 86Box: *"After showing a video, they don't
clear their last state, so the last frame of the video keeps showing... The
displays also don't go back to their correct state, if there has not been a
change to them - it will draw a line and nothing else. Or it will draw 'Time
Dilation' and 'The hole is open' and then stay that way the entire Time
Dilation mode time. The upper/lower displays often are out of sync."*

**The check came first** (`tests/flipper/ffe9.py`). A MODEL on the host says
what the canvas must hold for the game's state at the end of an image - the
score's line, the rule, the two lines of words with their figures, the
mode's bar, or the clip's frame by the model's step clock - from the words
`tools/fftable.py` holds, the clips' own blob through `tools/ffdmd.py`'s
reference decoder, and `sim/RULES.md`'s table of objectives. It reads
nothing of the display's own book-keeping. A game is played through the real
frame (the TEST engine, a key byte an image, the flippers by the model's
autoplayer): the ball served and `launch` left to end by itself; plunged and
played; into each wormhole (a clip that does not end dark, the view going
from one display to the other); a mode started in the hole and played for
its whole twenty seconds, its end said, the objective back; a ball saved,
served, and the plunger pulled ten images into `launch`; a pause. At the end
of every image the emulator's finished frame is read, and each display's own
bytes (the VGA's planes; the picture on the others) - in view or not.

**What must hold.** Each band of the canvas (the score, the rule, each line
of words, the bar, the rows between) on the glass is the model's canvas as
it is now or was at some image of the last SECOND - the time the display has
to catch up: 35, 30 and 25 images. A band caught in the one refresh it is
written in - right in the display's own bytes, right on the image before
and the image after - is counted apart. The display that is not in view is
judged a dot row at a time (nobody sees a line of it half made) and may hold
the words while a clip shows on the other.

| images of the scripted game with a band that is none of those | VGA | CGA | Hercules |
|---|---|---|---|
| **before** (the tree at b9fa6483b) | **765 of 1,928**, the longest run 3.6 s | **134 of 1,735**, 1.1 s | **528 of 1,466**, 3.2 s |
| ...of them in the mode's twenty seconds (its two lines, its bar) | 322 of 583 | 32 of 517 | 149 of 452 |
| ...the view came to the other display and it was not the model's | 8 times of 15, for 31 to 126 images | 8 of 16, 2 to 32 | 7 of 14, 5 to 61 |
| ...the display out of view behind the model, images | 1,494 and 975 | 952 and 867 | 1,094 and 484 |
| **now** | **0** | **0** | **4** (one arrival: below) |
| ...the view came to the other display and it was not the model's | 0 of 15 | 0 of 16 | 0 of 14 |
| ...the display out of view behind, images (the longest run) | 1 and 5 (5) | 1 and 1 (1) | 2 and 5 (5) |

(MartyPC; the VGA's frames are FLOORS, so its "before" is the least the
owner's machine does.) Every miss of the tree before is put down by the
check to ROWS WAITING IN THE MODULE (1,604 of 1,665 band-images on the VGA)
or a line the engine had not sent (58): none to a row the book-keeping
called written.

**The cause is the budget, and it is one cause for all three faults.** The
engine's signatures, the module's copies of its lines, its spans and the
glass agree; what they agree on is that the rows are OWED. Nothing pays
them:

1. **A frame of play gives the display less than one line.** The budget was
   read off the clock before the compose, less a reserve for everything
   still to come at its 95th centile (17,500 PIT counts on the VGA: 70k of a
   136k frame). Measured: 60 to 100 units on the VGA in play, where a line of
   words is 120 and the score 161 - and a line goes whole or not at all
   (section 48). The frame then idles a mean 57k to 77k clocks at its wait.
2. **So every line waits for `fd_write`'s bound** - half a second of calls
   that wrote nothing, then ONE group whatever it costs - and a display that
   owes everything (the words after a clip; the display the view comes to:
   nine groups) is paid a line every half second: "a line and nothing else".
3. **The bound is counted in calls that had SOME budget.** A frame with none
   is not a call. On a machine slower than MartyPC's VGA a frame of play has
   none, so nothing is ever written until the ball is held: the clip's last
   frame stands, and TIME DILATION over THE HOLE IS OPEN - the message's first
   line sent in a frame that had the room, its second never - stands for the
   mode.
4. **The other display was not written at all** until the view reached it,
   and then repainted by the same budget, in view.

**What changed.**

- **The display's time is the frame's own idle time** (`ffeng.asm ffe_dlate`,
  the verb `FFV_DLATE`). After the image's work and the wheel, before the
  wait for its sync, the clock says what is left with nothing still to come,
  so no reserve is taken: lines that are owed are sent (three at most), then
  the display shown is written, a line whole, then the other. A call is 168
  units at most (the biggest group) and the Shifts are sampled between calls,
  as the wait would have (section 27). 4,608 PIT counts are kept before the
  sync - 1,024 made the VGA's frames late (30 of 768): the pass ended 0.4k
  to 2.4k clocks before the rise, with the flip still to write. The pass
  writes nothing by force (`fd_nof`). The budget before the compose stands
  as it was: it is what writes under a ball.
- **A ball's box.** The image's box was composed before this pass and is
  written after the sync, so the display shown is not written by it when the
  ball of this image or the last is by a display (`ffe_dbox`: its place, a
  frame's half and a margin, against each display's box) - on the VGA also
  when the box on the glass lies over it, as ever.
- **Both displays are kept current** (`ffdmd.inc` with `FD_TWO`,
  `ffvdisp.inc`). The module has two sets of dirty rows: the display shown,
  and THE OTHER, which always holds the text layer, has its rows marked by
  every text call and is written a row at a time by the card's own writer
  (`fd_write2`) - VRAM on the VGA, the picture on the others, where nothing
  of it is owed to any glass. When the view changes display the two change
  places with their dirty rows (`fd_swap`) and NOTHING IS REPAINTED. When the
  other display is within two images of the camera's top speed of the view
  it is written FIRST (`[ffv_dpri]`). A clip's frames go to the display
  shown alone; if no display is in the view while a clip shows, the one the
  view is going to becomes the one shown.
- **The clear is the engine's.** A clip ends in one place (`ffe_display`'s
  `.cstop`: its last frame, a moving ball, the plunger; and a new game):
  the module owes the glass every row of the text layer (`fd_stop`), and
  the engine owes every line again (`ffe_dowe`). No clip's content can stay.
- **A wait is bounded whatever the frames have** (`ffe_display`, `[ffe_dage]`).
  Rows that have waited half a second of images with none written anywhere
  are given one group's budget whatever the clock says: one frame in that
  half second may run over. This is fault 3's floor, for the machine that has
  no idle time either.
- **The status page's turn is time's.** `[ffe_rot]` was a count of images
  that were not long; it is the sum of the frames' own periods now, in ticks
  of 65,536 PIT counts (73 and 109: four seconds and six).

`FF_ABI` is 7 (with section 56): a verb more, and `FFV_DSHOW`'s answer.

**Built, measured and taken out: writing the other display by force.** With
all of its rows written the image before it came into view, whatever the
frame had, that frame's display was 25k to 79k clocks - and it is the frame
of a chasing camera, which has least: the VGA's late frames went from 5 to 7
of 768 and the Hercules's from 8 to 15. In spare time and FIRST, it is right
on arrival every time in the check all the same (15 of 15, 16 of 16, 14 of
14).

**What it costs** (`ffe2.py --frames`, half refresh, 768 frames; clocks a
frame, mean / 95th / worst):

| | VGA | CGA | Hercules |
|---|---|---|---|
| the display before the compose, before this round | 9.2k / 36.7k / 71.2k | 7.9k / 29.2k / 50.5k | 9.2k / 32.4k / 58.3k |
| ...now | 8.0k / 25.0k / 73.8k | 7.1k / 21.7k / 59.8k | 8.1k / 31.5k / 60.2k |
| both displays in the time left (it is the frame's idle time) | 3.9k / 26.6k / 70.6k | 2.8k / 18.4k / 56.4k | 5.4k / 28.0k / 72.6k |
| the frame's idle time, mean: before, now | 56.6k, 53.6k | 70.8k, 69.1k | 77.4k, 73.0k |
| **late frames of 768**: before, now (two runs each) | 5 and 4, **4 and 5** | 5 and 6, **5 and 4** | 8 and 7, **12 and 16** |
| late frames of 6,144 (`--camera`): before, now | 40, 55 | 30, 35 | 50, 65 |
| ...at EVERY refresh, of 768: before, now (two runs each) | 158 and 175, 227 and 233 | 114 and 134, 142 and 149 | 183 and 184, 202 and 207 |

**Given up, and not solved then.** (105 mended the Hercules's displays; 92.1 has the late
frames now.)

- **Late frames are up a quarter of a percent** over the long replay on the
  VGA and the Hercules (15 of 6,144; the CGA 5), and at every refresh - a
  rate this machine is late at one frame in five as it is - by about 60 of
  768 on the VGA and 20 on the others. At half refresh the Hercules has 10
  to 16 of 768 (six runs of this round's last builds) where it had 7 and 8.
  Its extra are frames of a chasing camera that were inside
  2k clocks of their sync before: its rows written into the picture in spare
  time are paid to the glass after the next sync. Held down by: one call an
  image for the display shown on the 6845 cards, none when the view moves
  two rows or more with a ball in play. (Since section 90 a chase's images have
  the time, and on the Hercules that rule is gone: 105.5. The CGA keeps it.)
- **The Hercules, one arrival in a clip** (4 images of 1,475; 6 in an earlier
  run): a wormhole's
  camera goes to the other display at 28 lines an image, the display it
  arrives at wants the clip's every row, and the images of that move have
  seven scroll rows each and had no time, as the rows were written then (105.5
  has what they have now). It is right three images after the
  view stops. The tree before does the same (4 to 7 images).
- **Not run on a real VGA or in 86Box**, where the owner saw the faults. The
  floor above is the part that does not depend on a frame having time.
- **`ffe2.py --played`** judges the display the module calls shown; the
  other is `ffe9.py`'s. At every refresh on the VGA the module's word for
  "shown" is a frame old (a long image is not looked at), and the played
  check took the other display's dots for the plate's: 4 images "wrong"
  until it stopped judging a display it has no canvas for.

**Checked.** `ffe9.py`: VGA and CGA hold every line; the Hercules all but the
arrival above. `ffe7.py --only words` (a line whole or not at all, under a
cradled ball): 7 checks a card, none failed. That check starves the late
pass too now (`[ffe_dlmarg]`, the margin as a word): with it writing, rows
waited on 16 of the VGA's 240 images and the check's own "it bit" line said
NO; starved, on 118, 144 and 193. `ffe7.py` whole, `ffe8.py`, `ffe2.py`'s
trace, `--played` and `--camera`: section 56's list.

## 56. The table file: pixel order, and one copy of the clips (E13)

`docs/reports/FLIPPER-TABLE-FILE-2026-12-22.md` measured the file and named
two changes. Both are made.

**1. The VGA's art is stored in pixel order.** The six VGA `ART` chunks held
each band as four planes one after another - the order the card wants, and
the order that hides a picture's repetition from a byte-wise packer. The
same bytes a pixel after a pixel, same LZ4: 104,187 bytes become 71,774.
(Planes interleaved two bytes at a time, which a `MOVSW` could deal out:
86,619. Four at a time: 102,385. Not taken.) `ffload.inc ffl_v_upload` deals
the pixels to the planes: a sequencer write a plane, then every fourth byte
from that plane's first - `MOVSB` and `ADD SI, DX`, eight to a `LOOP`.

**2. The clips are in the file once.** The Hercules's own copy (15.8KB
stored, without `tilt`) is gone from its picture's first band; it reads the
chunk every card reads. It has no claim for it (eight held: SPEC.md 50), so
`flipper.asm ff_hclips` makes the picture's SECOND band's claim when the
clips are read - the band's bytes, a cluster for its read, the clips, a
cluster for theirs: 64,272 bytes - and reads the clips into a segment over
its tail (`OSAPI_SEG`, `SEG_SUB`). The band's own place is empty until the
picture is read, so **the raw ball frames are read there**: that is the
claim the early one would otherwise have made a ninth. The bands still part
at line 488 (with the clips behind it the second band may begin no higher
than line 473, and the raw ball chunk must fit it). The Hercules has its
`tilt` clip.

**The VGA and the CGA have the second map behind the clips** in one claim, when
both go into 64KB (640K's, whose map is 12,000 bytes: 24,702 and it). The VGA had
eight claims with a second ball and none left for its band buffer. Event
Horizon's map is 60,000 bytes and has its own.

*(Built first and taken out: the clips read LAST, behind the band already
in its claim. One read backwards through the file: 0.95 s on the launch.)*

| `EVENTHZN.FFT` | before | now |
|---|---|---|
| bytes, clusters | 284,497, 278 | **237,393, 232** |
| a VGA machine reads after the head | 151,542 | 119,129 |
| a CGA machine | 70,733 | 70,733 |
| a Hercules machine | 88,081 | 90,199 (the tilt clip) |
| the 360KB game disk, of 354 clusters | 318 | **273** |

| launch to the first frame (MartyPC, a 360KB floppy; measured; the VGA's are floors) | VGA | CGA | Hercules |
|---|---|---|---|
| before | 19.19 s | 12.72 s | 16.01 s |
| ...its reads | 12.82 s in 11 | 7.22 s in 7 | 9.32 s in 7 |
| ...unpacking | 3.85 s | 1.71 s | 2.11 s |
| ...the upload | 0.72 s (13.3 clocks a byte) | | |
| **now** | **17.69 s** | 12.87 s | 16.18 s |
| ...its reads | 10.73 s in 11 | 7.64 s in 7 | 9.45 s in 8 |
| ...unpacking | 3.48 s | 1.71 s | 2.15 s |
| ...the upload | 1.44 s (26.6 clocks a byte) | | |

The VGA's launch is 1.5 s shorter: 2.1 s less reading, 0.4 s less unpacking,
0.7 s more upload - the report's estimate was 13 clocks a byte more, and it
is 13.3. On a VGA that charges wait states both uploads are dearer by the
same writes. The CGA reads the same bytes 0.4 s slower and nothing of its
own changed: its chunks lie 32KB nearer the file's start, at other
cylinders (a read ends at a cylinder: section 20). The Hercules reads 2.1KB
more in one read more.

**Measured with E13 in** (MartyPC, 2026-12-22 and 23; one run each unless
said):

- **The model's trace** (`ffe2.py`): 60,000 steps a card, all 17 values the
  same on all three.
- **The played game** (`ffe2.py --played`, 359 images a rate): 0 wrong on
  all three at half refresh, with a display judged on 234, 301 and 254
  images where the tree before had it caught up on 15 of the VGA's.
  Retraces missed in its stress at half refresh: 2, 9 and 23 (2, 6 and 22
  in section 54). At every refresh: 0 wrong on the VGA and the CGA; on the
  Hercules 1 image, 7 pixels of the upper flipper changing pose in a late
  frame (section 52's kind: a write behind the beam; 0 in the run before).
- **The camera** (`ffe2.py --camera`): 0 images not the rule's on all three.
- **The scripted path** (`ffe1.py`): 239 images a rate a card and the fine
  scroll, none wrong; no retrace missed.
- **`ffe7.py`**: music, the DAC and a new game 71, 63 and 61 checks; clips
  29 a card; words 7 a card; none failed. **`ffe8.py`**: 52 of 52.

| | section 54 | now |
|---|---|---|
| the engine part | 48,646 | 49,156 |
| the VGA's module | 16,536 | 17,318 |
| the CGA's, the Hercules's | 14,290, 15,598 | 15,084, 16,392 |
| the spine, the load module | 10,044, 441 | 10,220, 489 |
| `FLIPPER.O88` | 38,987 bytes, 39 clusters | 40,872, **40** |
| a Hercules launch needs (the pre-check) | 386K | 392K |

No claim more is held on any card. Not done: the CGA's chunks were not
moved to cylinders that read as before; nothing here was run on a real
machine.

## 57. The shell: the desktop window

**What the player sees before a game and after one**: a marquee, the
selected table's picture, the tables found beside the package with each
one's best score, a read-out in the display's own dot font, the options, and
Play. An About card as every package has it (the class's `WC_ABOUT`, SPEC.md
11.104, and `apps/os88ui.inc`'s card). `tests/flipper/` drives a launch as it
always did: Enter in the window plays.

### 57.1 Where it lives

| | file | holds | here |
|---|---|---|---|
| the shell part, row 4, kind `S` | `ffshell.asm` | everything the window DRAWS and every press it hit-tests: the face, the controls (`os88ui.inc`: button, check box, radio group, About card), the band composer, the 5 x 7 font, a 17KB buffer for a table's picture | while the window is, and through a game where the launch leaves it room (93.5) |
| the spine's half | `ffshell.inc`, in `flipper.asm` | the callbacks as thunks, the block (`[ff_sh]`, `FFSB_*`), every file call and claim: the tables found, a table's name and picture read, the settings, the play | always |

A part of its own because a launch holds as many claims as an owner may on
the Hercules (5.7) and a game has no use for the window. Where it went, the price is paid
coming back: the part is read again (93.5).

A shell verb is entered as an engine verb is (5.2), with ES:DI = the block
and SI = the window, and answers AX = `FFSA_*`: nothing, play, the selection
moved (the spine reads its picture and calls `FFSH_NEWPIC`), or the settings
changed (the spine writes them). The part calls the kernel's drawing and
window-geometry cells with its own DS; it makes no file call and no claim
(SPEC.md 20.12.5), and reads and writes nothing through CS.

### 57.2 The tables

- **Found:** every `*.FFT` in the package's folder, by `OSAPI_FILE_FIND_SEQ`
  at the entry - the directory the launch has just read. Eight at most.
- **A table's name** is its header's (6.2). It is read once: the settings
  file keeps it with the file's name and size, so a table already seen costs
  no read. A file whose head is not an `FFT1` of this `FF_ABI` is not listed.
- **A table's picture** is chunk `FFC_SHOT` (26), one a desktop, packed as the
  others are, where the file's order puts it (102.2), `FFD_A` x `FFD_B` pixels. Event
  Horizon's (the other tables' are of the same sizes; what is stored was LZ4's figure):

| `FFD_CARD` | size | what | stored |
|---|---|---|---|
| `FFK_VGA` | 144 x 208 | the upper display and the black hole, cut from the table's own picture; the desktop's sixteen colours by nearest colour, no dither; four planes | 6,983 of 14,976 |
| `FFK_HERC` | 160 x 152 | the same cut for a pixel 1.55 tall, one bit, Atkinson's dither | 2,654 of 3,040 |
| `FFK_CGA` | 192 x 96 | the hole alone, for a pixel 2.4 tall: the display's lettering is six rows of mud there, and the window says the name itself | 2,033 of 2,304 |

  `tools/ffshart.py` makes all three from `art/eh-vga.png`, deterministic,
  nothing fetched; `--png DIR` writes previews to look at. Dithered, the VGA
  one packs to 11KB and reads no better. A whole table shrunk to this size
  is mud on every card and was not taken.
- **An EGA** (a colour desktop under 400 lines) shows the VGA picture with
  every fourth row left out, thinned in place when the picture arrives: 144 x
  156, cut to the card's 152 rows and stood in its middle, eight pixels of
  black at each side. Seen under a `VIDEO=ega` kernel on MartyPC's VGA
  (`flipper-window-ega`), and the window on 86Box's EGA (97.7); not on a real card.
- **A picture the planes cannot take** (`OSAPI_GFX_BLITP` refused: a VESA
  desktop, a window across two displays) is a black box. Stubbed.
- **The selected table** is the file a launch reads: `ff_fname` is written
  from the selection, and the settings keep its name for the next opening.

### 57.3 The face

*(The apron, 2026-12-24, picked by the owner of three looks: white cards and
their shadows on a dotted ground, as the cards on a machine's apron.)*

One window, 608 pixels of content on every desktop, three layouts by the
content's rows (picked at every verb from `OSAPI_WM_GEOM`):

| layout | desktop | content rows | picture | a logo dot | a read-out dot | the list's characters |
|---|---|---|---|---|---|---|
| tall | 480 lines | 280 | 144 x 208 | 6 x 6, 5 x 5 lit, corners cut | 4 x 4, 3 x 3 lit | 52 |
| mid | 350, the Hercules's 348 | 210 | 160 x 152 (an EGA: 144 x 152) | 6 x 4, 5 x 3 lit | 4 x 3, 3 x 2 lit | 50 |
| short | 200 | 155 | 192 x 96 | 6 x 2, both rows lit | 4 x 2, both lit | 46 |

Under the marquee the picture's card stands at the left. At the right, on one
pair of edges: the list's card with its heading ("Tables on this disk", "Best
score"), the read-out in a yellow line as wide as the card, the three buttons,
and the status line on a card of its own.

**The apron** (`ffw_apron`) is ONE list for the three layouts: an op and four
sides a row, a side a number into the layout's own edges (`FFW_EDGES`, 13
words) or into the ones every layout has. A side may be "and a card's shadow
past it", an op may stand a pixel inside its sides or outside, and a far side
is the first pixel past it, so two things side by side name one edge. **Every pixel is laid once**: the ground goes round the cards and
the buttons and not under them, but for Play's ring, which the shared button
draws two pixels outside itself. The window is `WF_OWNBG` (SPEC.md 11.90.1),
so the kernel lays no white first; the options' page and the wait for the
shell (`ff_shbare`) lay their own.

**The pattern's rows are counted from the window's top.** `OSAPI_GFX_FILL_PAT`
takes them from the screen's, and a drag replays the window's pixels where it
lands (57.9): a pattern laid by the screen would not meet itself at the next
paint. Across, a content's left is on a byte (SPEC.md 11.94) and the pattern
repeats in four pixels.

It is drawn as FIELDS (SPEC.md 119.6's way). Each of these is ONE drawing
call, composed first where it is composed at all:

- the **marquee**: FLOPPY FLIPPER in the display's font between two rows of
  bulbs, set into a band and put down by `OSAPI_GFX_BLIT1` under a pen
  (yellow on black; a one-bit desktop lights the set bits);
- the **picture**: `OSAPI_GFX_BLITP` with the clip walked (SPEC.md 5.4.3.6),
  or `OSAPI_GFX_BLIT1` on a one-bit desktop;
- a **list row**: one opaque `OSAPI_FONT_RUN`, white on black when selected,
  and one fill for the two rows of head room above it;
- the **read-out**: the table's name over `BEST` and its score - or `LAST`
  and the score of the game just played - in the 5 x 7 font
  (`tools/ffdmd.py`'s drawing, the one the table's display uses), a band and
  one blit, red on black;
- the **controls** are the system's: the button with its press, drag and
  release (it fires on the release, SPEC.md 13.5), the check box (13.15),
  the radio group (13.17). The spine's `WC_ONCLICK`, `WC_ONDRAG` and
  `WC_ONMOUSEUP` thunks hand the three edges to `os88ui_btnpress`,
  `_btndrag` and `_btnup`.

Nothing is filled and then drawn over but a card's face under its text, the
options' white under its controls, and what the About card stood on. One table is not an empty list: its row, and two lines saying the
others come on disks of their own.

**The one-bit faces are designed, not drained**: the CGA's picture is a
different cut, and its dots are two rows and both lit (one lit row in two was a
logo of dashes). Its window is 175 of the 178 rows between the menu bar and
the screen's last, which is what gives it the list's heading and the game's
keys on its options.

A sentence is
47 characters at most: the CGA's card holds no more (`ffw_s_read`'s length is
held to it).

### 57.4 The options

*(Section 95.5: balls, tilt and the flippers' keys are real, Difficulty and Camera gone, and the file is 1,020 bytes.)*

| control | setting | where it goes |
|---|---|---|
| Sound: AdLib if fitted / PC speaker / No sound | `FFY_SND` | `[fs_mode]` (section 14) |
| Music | `FFY_MUS` | `[ff_nomus]` |
| The dot display: the table's choice / every line / every other line / (Hercules) one line in three | `FFY_DLINE` | `FFV_DCLIP` 0FEh, the L key's own verb, called after `FFV_SHOW` as many times as it takes from the table's `FFP_DMODE` |
| Ball every refresh | `FFS_RATE2`, `FFYO_HALF` in `FFY_SET` | the link's `FFL_SET`: the player's yes or no, or the machine's own choice (section 101.3) |
| Fine scroll | `FFS_FINE` in `FFY_SET` | `FFL_SET`. **Greyed on a VGA**, whose scroll row is a line |
| Five balls a game, Tilt, The arrows flip | in `FFY_SET`'s high bits | section 95.5 |

The device and the music as the game's N and U keys left them are read back
when a game ends. The ball rate and the fine scroll as its 1, 2 and S keys
left them are not: they are the engine's own byte.

**The settings file** is `SYSTEM\APPDATA\FLIPPER.CFG` on the package's own
volume (SPEC.md 19.9, `apps/os88data.inc`), 1,020 bytes: the settings,
the table last selected, twenty records of a table's file name, its
size, its best score and its name, one table's picture and needs (93.5), and the rest of
each table's three best (95.4). Written when the options are done with a
change, at Play when one stands, and after a game that changed a best
score or the device. **A score or an option the disk will not take** (write protected, full, a CD, or no
such folder) is said on the status line, "Scores not saved: this disk will not take them", and
stays owed (`ff_cfgflush`, `FFSM_NOWR`): each later write tries again, and one that lands takes
the sentence down. The window then closes at one press, for it has said it. Until 2026-12-24 a
refused write was taken for one, and the score went without a word. The table last selected
alone is let go of in silence. `flipper-scores-nowrite-cga` is the row. `make flipperdisk`
makes the folder on all four disks.

**A file that is there and would not be read is never written over** (`ff_cfglook`,
`[ff_cfgwhy]`). The read at the opening is tried twice; if it fails, the window has the
defaults, and until it closes nothing is written: a score is refused with the sentence above.
Where no file was found it is looked for once more before the first write, for a folder
that would not be read says the same as one that has none. **An option changed and the window closed without Done** is
owed a write as Done would have it (`FFSBF_SET`, `ff_onclose`); refused, the window
shows the tables' page, which has the sentence.

### 57.5 Play, and the score coming back

*(Sections 93.4 and 93.5: the shell stays where it can, and what a launch wants is made ready while the window stands.)*

Play (Enter, or the button's release): the settings go where the game reads
them and `ff_launch` runs as it did. "Loading
the table..." and its bar (section 20) are on the window's status line.
When the bracket ends the spine reads the engine's score (`ffs_score`)
where the engine's header says it is (`FFE_SCOREP`), and the three best (95.3). Where the
shell part had to go it is fetched again and the picture after it, and the
window says "Back from the table..." meanwhile.

A launch that fails says its sentence on the status line and as a toast, as
before. Play is greyed, with the reason on the status line, when there is
no table or no display here can run the game.

### 57.6 Keys

| where | key | does |
|---|---|---|
| the tables | Enter | plays |
| | Up, Down | the table |
| | O | the options |
| | R | "Reload tables" (85.5) |
| the options | S, M, D, B, F, T, G, K | the sound's device, the music, the display's lines, the ball every refresh, the fine scroll, the tilt, five balls a game, the flippers' keys |
| | Enter, Esc | done |
| the About card | any key, any press | takes it down |

### 57.7 Measured (2026-12-22)

*(Section 93.7 has the opening's and the return's times now.)*

MartyPC; the CGA machine, cycle by cycle, a 360KB floppy; drawing calls
counted at the kernel's cells, the package's alone.

| | drawing calls | first call to last | disk reads |
|---|---|---|---|
| the first paint, one table or three | 23 (3 blits, 6 runs, 13 fills, 1 frame) | 149 ms | - |
| a selection | 6 (2 blits, 2 runs, 2 fills) | the rows and the read-out in the first frames, the picture when its reads end: 0.5 to 0.85 s | 2: the file's head, the picture |
| the options page | 63 | 162 ms; 12 displayed frames from the key, 2,855 pixels at most written twice (the ground, then the page) | 0 |
| a check box | 2 | 1 frame, nothing twice | 0 |
| a radio group's pick, by its key | 6 | 2 frames | 0 |
| back to the tables, a setting changed | 23 | 181 ms | 2, and 1 write (a sector: the rewrite in place) |

On the VGA machine the first paint is 18 calls (2 band blits, the picture's
one, 7 runs, 5 fills, 3 frames).

**Opening the window** (double-click to the face drawn; `ui.open`, three
times running on a fresh boot):

| | reads / sectors | guest seconds |
|---|---|---|
| before the shell: the old window | 4 / 45, then 1 / 18 | 8.9, then 7.0 |
| one table, never opened: its name read, the settings written | 9 / 76, 4 writes | 13.0 |
| one table, the second opening of a sitting | 8 / 61 | 11.6 |
| one table, after that | 5 / 48 | 9.0 |
| three tables, never opened | 11 / 89, 4 writes | 12.4 |
| three tables, after that | 5 / 43 | 9.3 |

The five reads of a settled opening are the package's own, the shell part,
the settings, the selected table's head and its picture: **two seconds on
top of seven**. Five tables never seen are four more reads once, by the
count above (not run). (The picture's directory entry is kept for the table the window
opens on since 93.5, which takes a read off an opening.)

**Coming back from a game**: 2.3 s from Esc to the shell part here, 3.3 s
to the face drawn (the part, the head, the picture: three reads); 2.8 and
4.4 on the Hercules.

**A launch** (Enter to the first frame, the CGA, twice running): 13.9 s and
13.5 s with 24 and 23 reads, where the package before the shell took 12.6 s
and 11.7 s with 18 and 15 - **the same sectors in more reads**. The launch
writes nothing and reads nothing more; its claims lie about 13KB higher than
they did (the shell's claim was made and given back first, and the spine is
1.7KB bigger), and the clips' claim, 28A00h to 2F600h before, is 2BE00h to
32A00h now: across a 64KB page, which a transfer may not straddle (SPEC.md
2.1.1), so its read is cut. Read off the claims' addresses, not proved
further, and not the shell's to mend: where a launch's claims fall against
the pages is the launch's, and was luck before.

| | before | now |
|---|---|---|
| the spine: image / bss | 10,044 / 829 | 11,406 / 1,200 |
| the shell part: in memory while the window is / in the file | - | 27,922 (code and data 6,406, the band 4,108, the buffer 17,408) / 4,669 |
| `FLIPPER.O88` | 38,987 bytes | 44,765 |
| `EVENTHZN.FFT` | 284,497 | 296,945 (the three pictures: 11,670 stored, a cluster's start each) |
| the 360KB game disk, of 354 clusters | 318 | 337 (the table 13, the package 6, there being a `SYSTEM\APPDATA` now) |

During play the shell costs the spine's growth and nothing else:
1,733 bytes (1,362 of image, 371 of bss). About 900 of them - the tables found, the settings, the
picture's read - could go into the shell part if a part may make file calls
(PiXEL's do, SPEC.md 106.5); section 5.1 says the spine makes them, and
that is kept.

### 57.8 Not done

- **Not seen on a real EGA card**, only on 86Box's and under a `VIDEO=ega` kernel on a VGA.
- **The best scores are the disk's**: a table's record is in the settings
  file of the volume the package is on. A table played from another disk
  has another record there.
- **More than five tables** scroll the list by the selection; there is no
  scroll bar. Eight at most are listed (`FFSB_MAXTAB`).

(Since done: help, section 66; the engine's words named in its header; a disk of
tables changed under the window, 85.5; the file's twenty records, 85.5.)

### 57.9 Moved and covered: the kernel's own copy of the window

- **A drag** never asked the window to paint: the kernel replays any window's
  pixels (SPEC.md 11.96.12). What it asks is that they be right where they
  land, which is the pattern's phase, above.
- **A raise** puts the pixels back too, for a window that promises they stand
  still while it is not drawing: `WF_SAVEU` (SPEC.md 11.96.1). The copy is a
  purgeable claim, so a launch that wants the memory has it.
- **The promise is made when it is true** (`ff_shsave`). The window is born
  without it, for its picture is still to come, and a picture that comes with
  the window wholly covered is not drawn and leaves the copy standing (SPEC.md
  11.96.18). It is made once the picture is in; withdrawn where another is to
  be read (`ff_shsoon`, step `FFPR_PIC`) and for a launch, whose score the
  copy would not have; and made again after.
- **On a CGA** the Disk window is the whole screen, so the way back is the
  Dock, and under an open Dock the kernel uses no copy (SPEC.md 30.6.1): that
  raise paints.

Rows `flipper-window-{vga,cga,herc,ega}` (`tests/flipper/ffwin.py`). Seen to
fail: the pattern by the screen's rows (3,371 pixels wrong after a drag of one
row), no promise, and a promise kept through a launch.

**The options to the tables**, MartyPC, frames from first change to last / the
most pixels drawn twice in one:

| | VGA | Hercules | CGA |
|---|---|---|---|
| the page before | 18 / 3,458 | 14 / 4,166 | 13 / 2,937 |
| the apron as first tried, the ground under everything | 26 / 28,980 | 24 / 15,167 | 20 / 7,735 |
| the apron | 23 / 610 | 20 / 877 | 22 / 770 |

**What it takes** (2026-12-24, with 85.6): one cluster of the 360KB disk; the window's
part 320 bytes more than the page before it and 6,950 packed. "Reload tables" keeps the
part packed (85.5) in a claim of `FF_KEEPKB` at most, read by whole sectors FROM THE
SECTOR IT BEGINS IN, so what counts there is its length and where it lies in its first
sector together. The bound is 28KB (the owner; it was 24, which ESCAPEMENT's engine
filled), and the row's is "under 27".

**A button is its key.** A release that fires goes where O, Enter or R go
(`ffw_v_up`), and a press on a greyed button is known by the button's own
flag, which every verb sets as it begins.

## 58. The model of 2026-12-22 in the engine (E14)

The table track's rounds of 2026-12-22 (`sim/CHANGES.md`, the four newest
entries) changed the model in four places, and for a round the engine ran
on the old ones behind a stopgap in `tools/fftable.py`. This section is
the port. `FF_ABI` is 9 (this round and the cover layer each took it to 8; merged, 9).

### 58.1 The four changes, and where each is

| the model (`sim/ffsim.py`) | the engine |
|---|---|
| **Sixteen launches.** On release `i = (charge - 1) / PL_SUB`; the ball is put at `plunger.x`, `plunger.rest_y - 512` with `vx = 0`, `vy = -PL_V[i]` | `ffphys.inc`, the plunger's branch of `ffp_ball_step`: one `div` a launch, the speed out of `FFQ_PL_V0 + 2i`, the place by `ffp_plplace` (a serve's own lines, now shared). `[ffp_rkey]` is forgotten: the ball was put somewhere |
| **One ball save a ball.** State word `saved` | `ffs_saved` (in the state block, so a new game clears it). `ffrules.inc`: `.launch` (no save for a saved ball), `.drain` (the save spends itself and marks the ball; a ball that ends clears the mark), `.hole` with a lock lit (the ball served after a lock is a new one) |
| **The first top lane after a launch settles the skill shot** | `ffrules.inc` `.toplane`: `skill_t` is cleared before the lane is compared |
| **A step with no way out is a head-on hit** (the end of `move()`) | `ffphys.inc` `ffp_move`'s `.stay`: both speeds halved toward zero and turned round, and the drop target met at the step's first lookup (`[ffp_hd]`) falls if it stands |

**The constants.** `FFC_KONST` lost `PL_V0` and `PL_K` and has `PL_SUB`,
`PL_STEP` and the sixteen words `PL_V0` .. `PL_V15` (the model's `PL_V[]`,
in the order of the pull) - by card, since they are found for a rate and
not scaled (140, 120 and 100 steps a second). The engine holds none of
them. `tools/fftable.py`'s `PLUNGER_LEGACY` and `PLUNGER_UNPORTED` are
gone, and a model constant the engine does not read fails the build again.

### 58.2 The proof: the step trace, and what its script must meet

`tests/flipper/ffe2.py`'s trace compares all 16 values of the snapshot and
the step count after every step, as before. Its script changed, because a
trace proves only the branches its game enters:

- **The games are chosen** (`SEEDS`, by card; the nudges are
  `sim/make_trace.py`'s): 60,000 steps must hold a ball SAVED, a saved
  ball LOST (it has no save), a skill shot settled by a lane that is NOT
  the wanted one, and the head-on step. The recorder counts each in the
  model as it records and the test fails if one is missing. On the VGA the
  second game is `make_trace.py`'s own (seed 98).
- **A short last game, the rattle** (`make_trace.py`'s `record_rattle`, at
  the card's own rate): all sixteen places launch at one speed - 1188 at
  140 steps a second, 1335 at 120, 1699 at 100 - that sends the ball down
  one top lane and on into the wanted one. No launch of `PL_V` does that,
  so only this tells the new skill rule from the old. The test writes the
  speed into the guest's sixteen words for that game and puts them back:
  possible because they are the table file's, not the engine's.

Measured 2026-12-23, MartyPC, every value identical:

| card | steps compared | saved | saved balls lost | settled by another lane | head-on steps | locks |
|---|---|---|---|---|---|---|
| VGA, 140 a second | 61,300 | 2 | 1 | 3 | 2 | 1 |
| CGA, 120 | 61,114 | 3 | 2 | 3 | 3 | 0 |
| Hercules, 100 | 60,928 | 2 | 2 | 5 | 2 | 1 |

Not met by any script: a SAVED ball locked and the ball after it lost
(`saved` cleared at a lock is exercised on the VGA and the Hercules only
as far as a lock happening; on the CGA no lock happens at all).

### 58.3 The plunger as the player sees it

**Nine poses on all three cards** (rest and pull 1 to 8, the record's
strip cut to what a pose changes). Section 31 feared for the Hercules's
store and the handoff had room for three poses there: measured after the
storage round (56), all nine fit everywhere, so no card takes every second
pose.

| the pose store, bytes | with three poses | with nine | the limit |
|---|---|---|---|
| VGA (lines of video memory after line 672) | 131 lines | 139 lines | 147 lines |
| CGA (a claim of its own) | 18,023 | 18,575 | the claim is the store's size |
| Hercules (behind the blur frames, in their claim) | 29,872 | 30,736 | 34,512 (64KB less the frames and a read's cluster) |

`tools/fftable.py` and the video modules had no limit of eight a sprite
but one `assert` in the packer (`FV_MAXPOSE`, `FFV_MAXPOSE` are the
flippers' `FFJ_NPOSE`, which is still 6).

**The pose** (`ffe_plpose`, the record's rule):

    pull = (2 * charge + PL_STEP - 1) / PL_STEP     state PLAY, the ball in the plunger's lane, a charge
    else, for 8 steps after a launch: the pull reached, halved for 4 steps, quartered for 4
    else rest

`ffphys.inc` leaves the charge a launch was made at and its step in two
engine words (`ffe_plrel`, `ffe_plt`: the picture's, not the model's
state); the way back is read off the step clock, so it is one image a
pose at half refresh and two at every refresh.

**It is looked at in every image that has a charge or a launch's way
back, long or not** (the head of `ffe_props`). A ball lying on the plunger
is a contact every step, so every image of a pull is a LONG one (24), in
which no prop is walked; left to the walk the pose stood three images
behind the charge. One `div` and a compare an image of a pull.

**The ball rides the cap** (`ffe_ride`, after the camera): while the pull
is not 0 and the ball lies on the plunger (`ffe_held`'s test), the ball is
DRAWN `ball_dy[pull]` lines lower - `[ffe_bcy]`, which from there on is
the drawn line. The camera has read the model's line before it, and the
model's ball does not move. The lines are the card's: `FFC_FLIP`'s
`FFJ_PLDY` is the offset of nine bytes, the record's `ball_dy` (0, 2 ..
16 of the table's lines) scaled by the picture's height: VGA and CGA 0, 2,
.. 16; Hercules 0, 3, 6, 9, 12, 16, 19, 22, 25. (`FFJ_PL1` and `FFJ_PL2`,
the charge at half and at full, are gone.)

**Checked** by `ffe2.py --played`, whose half-refresh pass now makes its
pull INSIDE the judged images (held from image 4 past the full pull, then
let go): every frame against the picture with the plunger in the pose the
engine reports and the ball at the line it reports, and the pose asked
for and the ball's line held to the rule above from the model's words.
Measured 2026-12-23, each card: poses asked for 0 to 8, the way back 4
then 2, 39 to 50 images with the ball riding, none against the rule, 0
images wrong at either rate. Looked at on each card: the cap down and the
ball on it at five places of a pull.

### 58.4 A fault this found: the last image's ball was kept only when something was due

`ffe_queue` keeps props off the wheel when their box is on the lines the
ball's two boxes may be on, reckoned from this image's ball and the last
one's. It stored "the last one's" below its test for an empty queue: the
first image of a queue used a place that could be seconds old. So a prop
that changed in the very image a ball left it could be committed straight
to the glass while the box that ERASES the ball - composed from the
picture, which still had the old pose - was waiting for the sync, and the
erase put the old pose back over part of it, for good (the module's
`gp` said it was done).

One save a ball made that certain: SHOOT AGAIN goes dark in the image the
saved ball drains, and the lamp lies in the drain. Seen on the Hercules in
`--played` (22 images of 359, 244 pixels: the lit lamp under a ball
save's dark one); the CGA runs the same code and did not meet it in its
game. The last image's ball is now kept every image. After: 0 wrong.

## 60. The cover: a ball on the floor is drawn under the ramp's rails

The owner: *"Build occlusion, then do an optimization pass on it as well."*
docs/reports/FLIPPER-OCCLUSION-2026-12-22.md is the study this follows.

### 60.1 The rule

The model keeps the ball's level every step (`ffs_level`: 0 the floor, 1 the
ramp). While it is 0, a pixel of the ball's frame that falls on a bit of the
table's **cover layer** is not drawn: what is on the screen there stays - the
plate, with the props' current poses. At level 1 the ball is whole. The
layer is art (`docs/plans/floppy-flipper/sim/ffcover.py`: the ramp's rails,
hoops and wires, a bit a pixel of each card's own plate), and it is made so
that a ball changing level cannot reach a cover bit: no case for the change.

**Not in a long image** (`ffe_long`, section 24): the engine sends
`FFG_FLOOR` with `FFV_BALLC` only when the level is 0 and the image is not
long. The frame a flipper strikes in has no room and the upper flipper
stands beside the ramp's right-hand rails; the ball shows over the rail for
that one image, as every image showed it before. `ffe_bfl` (after `ffe_bfr`)
tells the tests which was sent.

### 60.2 The table file

`tools/fftable.py cover_block` packs each card's layer as a **cover block**
(`ffabi.inc FFCV_*`) and REFUSES a layer whose bits or whose plate are not
the ones `art/eh-cover.json` records. The block is the tail of a chunk the
card reads anyway - the VGA's `BALL`, the other cards' first `ART` band -
so a launch makes **no new read and no new claim** (a Hercules launch holds
all eight an owner may); `FFP_COV` in the card's `DESC` is its offset there.

- **The near map**, read where it is: 16 bytes (10 used: a row is found by
  shifts) for every 4 lines from which a box can reach the map, a bit an
  address - set where a box that begins at that address and in those lines
  (six addresses, the tallest frame's lines) holds a cover byte. One look
  answers the usual image; a box that begins outside its lines is out before
  the map is read.
- **The fine map**, packed as runs a line and unpacked ONCE by the video
  module (`ffcov.inc ffv_covinit`) into its own segment: the cover in the
  card's own bytes, in one or two ZONES (60.7), with `FFCV_PAD` (5) empty
  bytes after every line and before the first, so a box that hangs off a
  side of the map reads nothing there. On the VGA bit p of a byte is the
  address's pixel p - its plane.

In the module's segment because the ring cards' blit has no segment register
to spare (DS its frames, ES the box buffer), and because no card has a claim
left for it. It is the module's last bytes and all 0 on the disk.

| | VGA | CGA | Hercules |
|---|---|---|---|
| the layer | 2,114 pixels, 1,285 addresses | the same bits | 6,295 pixels, 1,891 addresses |
| the block (resident, in the chunk it rides) | 4,736 bytes | 4,736 | 7,002 |
| ...stored (lz4, with its chunk) | about +1,680 | +1,680 | +2,680 |
| the fine map unpacked / the module's room | 13,368 / 13,824 | 13,368 / 13,824 | 20,316 / 20,992 |
| ...as one zone (the first build) | 22,048 | 22,048 | 33,863 |

`python3 tests/flipper/ffocc.py --count` unpacks each block the module's way
and makes EVERY READ a box can make of the map - six bytes from every first
address on every line of every zone, by the zone's rule - against the
layer's bytes there, and proves the near map misses no box that holds cover.

### 60.3 The VGA: the plate put back over the ball

`ffvga.asm`: the look (`FFCOV_NEAR`) is in `FFV_BALLC` where the new box is
placed; `[ffv_under]` is its answer and joins the idle test (a ball that
stands may be under a rail in one image and over it in the next: a long
image). `ffv_cover` runs after `ffv_planes` at each of the three compose
sites: for each covered address of the box, the sequencer's map mask is that
address's covered pixels and ONE latched byte goes from the box's save area -
the plate under the box, with the pose-to-be `ffv_ppatch` wrote there - onto
the composed box. The erase is untouched: the old box goes back from its
save area, which never held the ball.

### 60.4 Checked

- `tests/flipper/ffe1.py`'s `Picture` leaves a floor ball's pixels out where
  the layer has a bit, so **every picture check judges the cover**: one
  pixel of a floor ball over a rail, or one cut out of a ramp ball, is a
  wrong image. `ffe2.py --played` counts its images with the ball on cover.
- `ffocc.py --check`: a ball PUT at places where its frame lies on cover,
  on the floor and as on the ramp, each finished frame against the picture.

### 60.5 The CGA and the Hercules: the cover in the ball's mask

`ff6845.inc`: the same look in `FFV_BALLC` (the sprite's first byte and
line; the near map is in the picture's first claim). `ffv_blit` lays the
ball's rows that lie inside the fine map's lines with the cover's word ORed
into the mask - the table is kept there - and taken out of the frame; rows
above and below the map are the plain ones. The box was refilled from the
picture, which holds the props' poses, so what stands over the ball is the
plate as it is now. Eight instructions a word where the plain row has four.

Memory: 60.7 has it, after the zones.

### 60.6 The optimisation pass (2026-12-23)

Measured with `ffocc.py --price`: the replayed game of `ffe8.py`, 768 images
at half refresh, the cover switched off in the running module
(`[ffv_cvmask]` = 0) and then on, the same boot. CPU clocks, MartyPC; the
VGA's are floors (no ISA wait states there). The marks themselves and the
flag's test are about 45 of every "look" figure (what a build with the cover
switched off reads).

| | before | after | what changed |
|---|---|---|---|
| the look, a ball below or above the map's lines | 290 to 320 | **137** | the near map has rows only for the lines a box can reach cover from, and one compare (`sub`, `cmp`, a line above wraps) is out before it is read. The lower flippers are below every rail |
| the look, inside those lines, nothing in eight addresses | 290 to 320 | about 320 | the row by shifts (16 bytes a row for 10), and the byte tested before its bit is found; the compare above costs here what those give back |
| the look, the mean of every compose | VGA 276, CGA 293, Hercules 301 | **210, 237, 221** | both |
| VGA, `ffv_cover` with rows under cover (39 calls) | mean 7,907, 95th 8,882, worst 8,882 | **5,140, 7,088, 7,095** | the scan by WORDS, straight code for each width a box has (4, 5, 6 addresses), the puts by displacement: a line of six was 330 clocks of looking, and is about 150 |
| CGA, the blit with rows under cover (111 calls) | 6,457 (plain: 3,600) | 6,534 (3,582) | nothing: see below |
| Hercules, the same (56 calls) | 10,535 (plain: 5,859) | 10,632 (5,830) | nothing |
| the cover in all, a frame over the run | VGA 634, CGA 707, Hercules 638 | **445, 662, 566** | |
| retraces missed in 768, cover on / off | VGA 6 / 6 and 7 / 6; CGA 0 / 0; Hercules 11 / 8 and 10 / 8 | VGA 7 / 7, 6 / 7; CGA 0 / 1, 0 / 0; Hercules 12 / 8, 10 / 8, 14 / 8 | under what a run can show: an experiment that added 60 clocks to the ENGINE moved the Hercules's count with the cover OFF from 8 to 16 |

The study's prototype paid 1,105 clocks at the median of every compose (its
rectangle and its coarse map) and 7,992 under a rail; 1,140 a frame.

**Tried or weighed, and not kept:**

- *The ring cards' covered row.* It is 17 bytes of code a word where the
  plain row is 7, and the 8088 pays by the byte; the same merge written with
  XOR, or from an inverted map, is 17 too. Of the rows laid under cover in
  an autoplayed game a quarter hold no cover (a test a row loses) and 68% of
  the WORDS hold none: a test a word would give back about a seventh of the
  covered blit (0.4k CGA, 0.7k Hercules, by its bytes; not built - it is
  the next thing to try if the Hercules needs it).
- *Withholding the cover in an image that is three quarters of the way to
  long* (built on the Hercules, measured, taken out): 2 of 56 covered blits
  withheld, and no fewer late frames.
- *A put by MOVSB on the VGA*: the pointers it needs are more bytes than the
  two moves it replaces.
- *Spans a line in place of the bitmap* (the Hercules's 34KB): a covered
  blit would first build the box's cover from the spans, about 5k clocks
  where the bitmap's cost is the 4.8k above. Not built: the bitmap fits.
  What was built for the memory is 60.7's zones.

**The worst frame.** A flipper's strike is a long image and a long image has
no cover (60.1): the dearest frame the game has pays the engine's two
compares and the module's flag test, about 45 clocks. A frame that is NOT
long with the ball under a rail pays 5k (VGA), 2.9k (CGA) or 4.8k
(Hercules) once.

### 60.7 The map in two zones: 9KB and 13.5KB back (2026-12-23)

The first build kept the fine map as one rectangle and left the Hercules
33KB free at its first frames, with help pages still to fit. The ramp goes
round the table: under its top crossing the cover is two rails with nothing
between them. So the map is kept in **zones** (`ffabi.inc FFCZ_*`), top one
first, each beginning on the line the last ended:

- the first zone, down to the line the crossing ends on, is every address
  from the cover's first to its last;
- the second keeps the two sides alone, a pad between: a box whose first
  address is under `FFCZ_MID` reads its line at that address less
  `FFCZ_XL`, one from `FFCZ_SPLIT` on at it less `FFCZ_XR`, and one between
  them - the middle - has no cover in this zone and is laid plain.

`tools/fftable.py` chooses the line and the gap that keep the fewest bytes
(this table: VGA and CGA lines 123-171 at 67 bytes and 172-451 at 36;
Hercules 192-267 at 66 and 268-704 at 35), or one zone when two save
nothing. The VGA's `ffv_cover` and the ring cards' blit take a zone at a
time; a ball across the line two zones meet on is laid part in each
(`ffocc.py --check` puts balls there, left, middle and right).

| | VGA | CGA | Hercules |
|---|---|---|---|
| the module's map | 22,528 -> 13,824 | 22,528 -> 13,824 | 34,304 -> 20,992 |
| the module | 40,622 -> 32,144 | 38,096 -> 29,736 | 51,180 -> 38,212 (17,318, 15,084 and 16,392 before the cover) |
| `FF_NEEDKB_*` (252, 310, 392 before the cover) | 272 | 330 | 421 |
| free in the arena at the first frames, read off `mem_tab` on MartyPC's 640KB machines | 147.5KB | 118.5KB | **41KB** (33KB with one zone, before this round's other 5KB of engine and head) |
| what it costs: the cover's work in an image under a rail (60.6's "after") | 5,140 -> 5,748 | 6,534 -> 7,292 | 10,632 -> 11,346 |
| the cover in all, a frame over the run | 445 -> 469 | 662 -> 774 | 566 -> 615 |
| retraces missed in 768, cover on / off, the same boot | 10 / 9 | 1 / 2 | 15 / 13 |

The 0.6k to 0.8k more under a rail is the second zone's setup (the same
compares and one multiply again, through a segment prefix on the ring
cards). It could be halved by working both zones' rows out before DS goes
to the frames; not built.

**Measured at the end** (`ffe2.py --frames`, 768 replayed images at half
refresh, the build of 60.6, the cover on and then switched off with
`FF_NOCOVER=1`): compose mean / 95th / worst VGA 12,549 / 24,651 / 31,139
(off: 12,136 / 22,252 / 32,880), CGA 15,745 / 24,615 / 33,326 (14,829 /
24,462 / 33,218), Hercules 21,980 / 30,458 / 58,402 (21,444 / 29,657 /
58,402); the frame's mean 137,001 (136,927), 159,544 (159,528), 189,315
(189,473); retraces missed 9 (8), 2 (2), 13 (14). A launch: no read more
(11, 7 and 8 reads); 19.3, 14.3 and 17.7 s of guest time on a 360KB floppy
(19.4, 13.9 and 17.2 with the block in the file and nothing reading it; no
launch was timed on this tree before the block).

### 60.8 What else lies in the map's room, and the VGA's module 6KB smaller (2026-12-24)

The VGA's module was 45,760 bytes and is 39,553, held for as long as a game and, with the window open, before
it. Nothing on the screen is other than it was, no per-frame path has an instruction more but where this says so,
and the three table files are byte for byte what they were.

**The map's room (`FFCV_FINEV`, 13,376 then: Event Horizon's cover was 13,368 unpacked, ESCAPEMENT's 13,327; 60.9 has it now) has three
tenants**, `ffvga.asm`'s sections `.once` and `.state`:

| bytes of it | what | while |
|---|---|---|
| the first 1.5KB | what runs ONCE: `FFV_INIT` and all that it alone calls (`FFV_ONCE` ... `FFV_STAY` round each) | until its last act, `ffv_covered`, unpacks the map over them |
| the last 1.7KB | what runs A PALETTE BY STATE (82): `ffvpal.inc`'s code and tables (`FFV_STATE` ... `FFV_STAY`) | the game, of a table that has one: 640K |
| all but the last 1.7KB (`FFCOV_HROOM`, 12,144; the header's `FFM_HROOM`) | help's chunk, notes and glyphs (66) | help is open |
| all of it | the cover's map | the game, of a table that has a cover |

Three rules follow, and each has something that holds it:

- **`FFV_INIT` is called once to a module as it was fetched.** The spine drops the module after every launch
  (`ff_unload`) and fetches or unpacks it afresh; a spine that kept one across games would have to stop.
- **A table has a palette by state or a cover, not both.** `tools/fftable.py` refuses it, and `FFV_INIT` drops the
  cover. (A table with two ends, 111, is the other kind and may have one: ESCAPEMENT does.)
- **Help has `FFH_ROOMV`, 8,192 bytes (60.9), at the least**: the module does not assemble with less, and
  `tools/fftable.py` holds the pages to it.

The rest:

| | bytes |
|---|---|
| what runs a palette by state, in the room | 1,663 |
| what runs once, in the room | 1,456 |
| the copy of `FFC_FLIP`: 1,928 (`FFJ_BYTESV`) where 3,072 were kept; what only the engine reads is not wanted here | 1,144 |
| the cycles' and the mood's words (54, 32) lie over the palettes by state's: a table has the one kind or the other | 688 |
| the map's room: 13,824 was no table's | 448 |
| wide latch copies: 32 rows of straight code, not 64, begun by an AND and not a compare. Up to 31 rows of more than 14 addresses are some 10 clocks quicker; 42 (a flipper whose pose on the glass is not known) some 20 slower in 13,000 | 262 |
| the displays' two tables stand at the module's 0100h, not on the next 256 line of 255 spare bytes | 240 |
| the displays' source without the clips' own clock and four calls no module makes (`FD_STEPPED`; 208 on the CGA and the Hercules too) | 224 |
| a loose thing's state without what the small cards alone keep of it | 90 |

### 60.9 More zones, none shorter than the ball: 1.8, 3.3 and 4.6KB back (2026-12-24)

A module's room is the biggest table's cover, and Event Horizon's two zones held it up on the ring cards,
ESCAPEMENT's eleven on the VGA. Event Horizon has **three** now, the fewest that are smaller than ESCAPEMENT's,
and ESCAPEMENT up to **twenty** (`FFCV_ZONES`; 20, 18 and 19 are its fewest bytes, each zone's own 30 counted).

**No zone is shorter than the ball** (`tools/fftable.py more_zones`): what a zone costs in a frame is its set-up
where a ball lies in it, and so a ball never lies in more than two. ESCAPEMENT's had lain in three on the Hercules.

**The walk ends itself.** A record behind the last zone lies below every line (`Z_NONE`), so finding a ball's
first zone asks one thing a zone and not two; a ball that comes in from the zone above is on the next one's first
line, and nothing is multiplied by 0; the VGA selects its map mask once, not once a zone. That is what pays for the
walk being longer.

| | VGA | CGA | Hercules |
|---|---|---|---|
| Event Horizon's map | 13,368 -> 9,887 | 13,368 -> 9,887 | 20,316 -> 15,279 |
| ...its block, in the file and a claim | 4,736 -> 3,912 | 4,736 -> 3,912 | 7,002 -> 6,066 |
| ESCAPEMENT's map | 13,327 -> 11,347 | 11,163 -> 10,355 | 17,401 -> 16,229 |
| ...its block | 7,778 -> 7,926 | 7,156 -> 7,268 | 11,004 -> 11,134 |
| the room (`FFCV_FINE*`) | 13,376 -> 11,392 | 13,824 -> 10,368 | 20,992 -> 16,256 |
| **the module** | 40,321 -> **38,513** | 45,040 -> **41,728** | 54,784 -> **50,192** |

The cover's work with rows under cover, the routine run at the same 260 places of a ball with the interrupts off,
before and after, MartyPC's clocks (mean / worst):

| | VGA, `ffv_cover` | CGA, the blit | Hercules, the blit |
|---|---|---|---|
| Event Horizon | 6,300 / 9,464 -> 6,265 / 9,300 | 8,014 / 9,122 -> 7,947 / 8,862 | 12,187 / 13,442 -> 12,100 / 13,182 |
| ESCAPEMENT | 8,108 / 13,112 -> 8,024 / 13,001 | 8,757 / 9,974 -> 8,712 / 9,812 | 12,828 / 14,294 -> 12,840 / 14,204 |

Every read a box can make of all six maps was made on the host against the layer, 200,000 of them, and none is wrong
(`ffocc.py`'s `reads`, which knows now that a box beside all that a zone holds is laid plain).

- **`FF_ABI` is 19.** A table file made before would load and have no cover, and nothing would say so: it is another
  version, and is not listed.
- `FFH_ROOMV` is 8,192, the biggest table's help being 4,931 and a kilobyte of notes.
- **ESCAPEMENT's covers are 45, 13 and 27 bytes short of the rooms.** One that grows stops the build with both
  figures: raise that card's `FFCV_FINE*` by sixteens.
- **`NEEDKB`** counted modules that are gone. Read off `mem_tab` through a launch, and 6 over the most, as 93.6 has
  it: Event Horizon 288, 322 and 408, 640K 302, 284 and 376, ESCAPEMENT 286, 306 and **408: it had said 380 and
  took 400**, so a Hercules between the two would have begun the launch and refused it.

## 61. The skill shot's page, and a plunger that ends a clip (E14)

`sim/DISPLAY-SKILL.md` and `sim/CLIPS-RULE.md` 4b, ported. (This is
section 58's round; the cover took 60 meanwhile.)

**4b.** In `ffe_display`, once an image, after the clip's start: a clip
that shows while the state is `ST_PLAY` and there is a charge stops
(`.cstop`: the words are owed again). The launch's two seconds no longer
cover a pull.

**The page is up** when no clip shows, the state is `ST_PLAY` and no ball
moves (`ffe_held`'s answer for this image) - asked every image the display
looks at its words, holding nothing. While it is up there is no message
(the one showing is taken down), and the status page takes no turn. It is
a KIND of the display's text, 4 (0 an objective, 1 a message, 2 the
pause, 3 an attract page), with the signature

    the wanted lane | the blink << 2 | (the notch + 1, or 0) << 3

where the blink is the lamps' own turn (`[ffe_bk]`: the wanted lane's lamp
and its cell pulse together) and the notch is `(pull - 1) >> 1`.

**What is sent.** Line A is the table file's `PLUNGE FOR`; line B and the
mode's clock are not written while the page is up; dot rows 16 to 23 are
the PICTURE, a fifth thing the engine may owe (`[ffe_dpend]` bit 16, sent
before the words' lines). `ffe_skillpic` makes its eight rows of sixteen
canvas bytes - the arrow's two or dark, three cells of four, two dark -
from the table file's pictures and hands them to `FFV_DTEXT` with AL = 4,
new: the module compares each row with its text layer, stores from the
first byte that differs and marks the span to the last that does, so a
blink is four bytes on six rows and a move of the aim two bytes on four.
It forgets line 2's words (they are not on their rows any more).

- **Coming up**, the picture and the words go onto the text layer at once,
  whatever the frame has left (no ball moves). Left to the frame's budget,
  a row written first showed what the last words had left on it, and on
  the CGA the words took over a second behind the blink's pictures.
- **Coming down** (the kind changes from 4): the rows are sent dark first,
  then both lines and the clock, each as the frame's budget allows, as
  after any change of words.

**The pictures are the table file's** (`FFC_SCENES` #0, `FFW_SKILL`, 224
bytes): the line; six cells of 8 rows x 4 bytes - hollow, bright, dim,
and each with the aim in it; the arrow, 8 rows x 2. `tools/fftable.py`
reads them out of the page's own source (`sim/ffui.js` `SKILL_*`), so the
engine holds none and a table may draw its own. The plunge's objective,
which shows while the ball climbs the lane, is SKILL SHOT / BLINKING LANE.

**Checked** by `tests/flipper/ffe9.py`, whose model now says the page
(from the state's words alone: the clip, the state, the gate, the ball's
place and speed, the charge, the wanted lane, the lamps' blink) and says a
clip is over when the plunger is drawn. A new phase plays it: a ball
saved and served, `launch` to its end, the page for a second and a half,
the plunger held through all four notches to the stop, let go. Beside the
glass's verdict of section 55 (a band is the model's of the last second)
the page has its own: from its first second on, its words and picture are
the model's of the last 5 images - a blink is 6, 5 and 4 images - but for
single images caught in the refresh they are written in.

Measured 2026-12-23 (MartyPC), each card: the page up on 374 to 551
images, both halves of the blink, the aim in each of the three cells and
the arrow, all nine pulls; the page's verdict holds on all three; VGA and
CGA hold every verdict. **The Hercules does not hold the glass's**: beside
the arrival at the other display that section 55 left (6 images), line B
waited more than a second on 4 images after a mode's end (14 in a run made
beside two others). Not found: whether that is this round's (a different
game is played since the launch speeds changed, and an image carries the
plunger's look and the page's tests) or was there. (Section 105.5 found it and mended it.)

## 62. HORIZON standing, the locked probes, and the head's buffer (E14)

**HORIZON on the CGA and the Hercules: nothing to change.** The plates
show the seven targets fallen now and a target's strip is `off` (fallen,
the plate) and `on` (standing). The engine's lamps 6 to 12 are "a target
that is up" (`ffe_lamps`, the bank's bits) and pose 1 is `on`, so every
target that stands is drawn standing at a serve and at a new game as any
lit lamp is. Looked at on both cards: seven standing at the serve; with
the bank poked to 2Ah three stand (O, I, O) and four are empty slots; back
to 7Fh all seven stand. What the owner saw ("the HORIZON letters don't
fall over/change when hit") was the old strips, whose two poses were one
picture.

**The locked probes** (`sim/ffui.js`: the ball's roll frame 3 + 40 i at
the hole's centre, x - 20 + 20 i, 20 lines under it, for i < locks). Three
SPRITES made by `tools/fftable.py` - pose 0 the plate, pose 1 the plate
with that frame of the ball on it, less any pixel under the cover - with a
driver of their own, `FFJK_LOCK` (10): pose 1 while `FFJD_A` < `locks`.
Class SLOW: they go to the glass by the wheel. They change at a lock and
at the third lock's release only, and are looked at in the props' walk,
which the state's hash already starts when `locks` moves: no clock an
image, three compares a walk.

| | VGA | CGA | Hercules |
|---|---|---|---|
| a probe's box | 20 x 13 pixels | 20 x 13 | 40 x 21 |
| the pose store, bytes (was -> is) | 44,480 -> 46,080 (144 of 147 lines) | 18,575 -> 18,965 | 30,736 -> 31,366 of 34,512 |
| `FFC_FLIP`, bytes more | 66 | 66 | 66 |

Looked at on each card with `locks` poked to 0, 1, 2 and 0: none, one,
two, none. (In attract none is drawn: section 65.)

**The head's buffer is 21,504 bytes** (`FFE_HEADSZ`, was 20,480: 42
sectors, still one read). The head - every card's inline chunks - stood at
20,454 with attract's data in; the three sprites' records on three cards
are 198 more. The buffer was the engine's own (it is in the table's room since 85.3), so the price was
1,024 bytes of the engine part on every card: 52,234 bytes of 64KB. The
Hercules, the card with least free at a launch, launches and plays with it.
The head is 20,652 of 21,504 now.

## 63. The round's whole pass, and what it found (E14)

Run 2026-12-23 on MartyPC, on the merged tree: this round's port and
display work, the cover on all three cards, attract, the fine scroll on by
default (the checks turn it off at a launch, `ffe1.py`'s `Game.start`).
VGA figures are floors.

**Two faults the pass found, fixed here.**

1. **The page coming up ran three serves late on the VGA.** Its picture
   and words go onto the text layer at once (61), 26k clocks, and the rows'
   budget had been reckoned before them. What the frame has left is read
   again after them. Late frames from it: 3 of 768 -> 2.
2. **The score never came back after a clip cut by the plunger.** A clip's
   stop owes the glass every row; the score's group is seven rows, 168
   units; a frame of a pull (the ball on the plunger is a contact every
   step, 36k clocks of physics an image) gives 124 to 162. The wait's
   bound (55: half a second of images with nothing written) began again
   whenever FEWER rows waited, and the page's blink writes a few rows six
   times a second - so the score's rows never aged, and the launch clip's
   top seven rows stood over the page for the whole pull (`ffe9.py`, VGA:
   15 images past the second it is given, in every run). The age now
   starts again only when NOTHING waits. VGA and CGA hold every verdict
   after it.

**Two faults of the checks, fixed.** `ffe7.py`'s words check rendered
"the words" from the module's copy of line 2, which the page forgets: with
the ball parked on the plunger it now expects the page's lanes, and looks
at up to eight images for one not caught mid-blink. `ffe9.py` found where
the Hercules's field sits at image 0, when the fine scroll that a launch
begins with may still be on the glass: a run could begin with every band
"not on the glass" (1,606 images of 1,649). It finds it again at image 12.

**The invariants.**

| | VGA | CGA | Hercules |
|---|---|---|---|
| `ffe2.py` step trace, every value | 61,300 steps, all matched | 61,114, all matched | 60,928, all matched |
| `--played`, half refresh / every refresh, images wrong | 0 / 0 | 0 / 0 | 0 / 0 |
| ...the plunger: poses asked, against the rule | 0 to 8, none | 0 to 8, none | 0 to 8, none |
| `--camera`: the top line not the rule's, of 6,144 images | 0 | 0 | 0 |
| ...the ball's line out of the view | 0 images | 20 images, worst 28 lines | 0 |
| `ffe1.py`, 239 images (and again with the fine scroll on) | 0 wrong | 0 wrong | 0 wrong |
| `ffe8.py` | all held | all held | all held |
| `ffe9.py` | holds | holds | does NOT: 7 images |

The CGA's 20 images are the camera's rule doing what `sim/CAMERA.md` says
(0 images differ from the rule): the gap the owner called least important,
met in this game and not in the last round's.

**The Hercules and `ffe9.py`, on a quiet machine**: 7 images of 1,660 with
a band more than a second behind - 4 are the arrival at the other display
in a wormhole's clip that section 55 left, 3 are line B after a mode's
end. With two other emulators running beside it the same run gave 10 to
14: the check's count moves with the host, so the verdict is the quiet
one. It is real, it is small, and it was not there in section 55's run;
whether this round's code or its different game made it was not found. (Mended: 105.5.)

**Late frames, half refresh, of 768** (`ffe2.py --frames`): see the table
after this section's last runs, below.

| late frames of 768, half refresh | VGA | CGA | Hercules |
|---|---|---|---|
| before this round (55) | 4 or 5 | 4 or 5 | 12 to 16 |
| the round whole, before fault 2's fix | 8 | 2 | 18 |
| after it | 12 | 2 | 10 |
| the display's part, clocks a frame, mean / 95th / worst | 10,893 / 49,433 / 68,597 | 6,355 / 18,254 / 50,692 | 6,344 / 18,263 / 57,633 |
| the displays' late pass | 4,654 / 26,939 / 54,614 | 3,057 / 18,823 / 48,943 | 4,842 / 28,519 / 64,241 |

On the VGA the round costs 7 late frames of 768: 2 are the page coming
up, about 4 are fault 2's fix (a group forced through after half a second
of rows waiting, where it used to wait for ever), and one frame of 148k
clocks in the keys' part came with the other rounds' merges and is theirs
to say. The Hercules gained by the same fix: rows that waited were being
retried image after image.

`ffe7.py` whole: music 71, 63 and 61 checks, clips 29, words 7 on the
VGA, the CGA and the Hercules, none failed. A launch, Enter to the first
frame, guest seconds: VGA 19.3 (11 reads), CGA 14.4 (7), Hercules 16.9
(8). The parts, bytes: the engine 52,252 of 64KB (49,156 before the round:
1,024 are the head's buffer, the rest this round's code and the rounds
merged beside it), `ffvga` 40,708, `ffcga` 38,182, `ffherc` 51,266, the
spine 11,586, the shell 27,922; `FLIPPER.O88` 49,373; the table file
260,085; the 360KB disk 306 of 354 clusters (294 before).

## 64. Attract mode

The owner's request (2026-12-22): "When a game is not playing, scroll up at
1x speed, stop at the top for 1/2 second, scroll down, stop 1/2 second,
repeat. Quickly blink all of the option lights in sequences (within their
own groups)". The RULE is the table track's
`docs/plans/floppy-flipper/sim/ATTRACT.md`, which the browser build obeys
(`web/tables/event-horizon/table.js`); this section is what the engine does with it and
where it differs. The code is `apps/flipper/ffattr.inc`, included by
`ffeng.asm` and called from it at marked places (search `ATTRACT`); the
engine holds the interpreter and a table brings its own show.

### 64.1 The table file: `FFC_ATTRACT`

Chunk id 27 (26, which the table track proposed, is `FFC_SHOT`), card
`FFK_ALL`, INLINE in the head: 337 bytes for Event Horizon, of which 237
are `sim/attract.json`'s `chunk.b64` byte for byte (`tools/fftable.py`
`attract_chunk`). The engine finds it in the head's directory by itself
(`ffa_init`): no word of the link block, and no change to the spine.

    +0   byte   1 (the format)
    +1   byte   G, the groups (1 to FFA_MAXG, 16)
    G groups (FFAG_*): bytes n, period, phase, steps, pay; n lamp numbers;
                       `steps` words of mask (bit i = lamp i of the list)
    then THE DISPLAY'S PAGES:
         byte   P
         P x FFAP_SIZE (33): byte FFAP_WHEN (1 = only once a game has been
                played), two lines of FFW_COLS as an objective's are
                (figures by FFWC_*: BEST SCORE's second line is FFWC_HIGH)

The pages ride here, not in `FFC_SCENES` #0 as `ATTRACT.md` suggested, so
that chunk's four words and the link block are as they were. The tool
refuses a show in which a lamp is in no group or in two, one with more
groups than `FFA_MAXG`, or one whose groups are not paid 1 to G. A table
file with no such chunk plays: attract pans, no lamp moves and the display
says what it did. `FF_ABI` is not raised (an older file is still read and
an older engine skips the chunk).

P with bit 7 set (`FFAP_OWN`) is a table that shows its own pages: no bytes
follow, the engine turns them and the table is told which (`[ffa_pgi]`) when its
`PAGEQ` is asked (64.7).

(The page `PRESS H / FOR HELP` was left out until the help pages existed; it
is in since section 66, and the chunk is 370 bytes.)

### 64.2 When it runs

- **The shipped engine opens in attract** (`FFE_INIT`, `[ffa_auto]` = 1), in
  place of the game it used to start: the window's Play brings the table up
  panning, and any key that has no work of its own starts ball 1 (98.1).
- **Five seconds after a game is over**: `5 x FFP_FPS` frames counted only
  while the state is `FFST_OVER`, no clip shows and the game is not paused;
  the count starts again if a clip shows. Enter or R in those five seconds
  starts a game at once, any other key from a second and a half on (98.1).
- **The TEST engine (`FFTEST=1`) opens in a game and never enters attract**
  (`[ffa_auto]` = 0) until its host writes 1 there: every test written
  before attract drives a game from the first frame. `tests/flipper/ffe10.py`
  is run on the SHIPPED engine.
- The scripted path (`FFS_PATH`, a bench's) shows in place of attract's
  image as it does in place of a game's; attract's clock stands meanwhile.
- **The pause (P) holds attract** as it holds the model: the view and the
  lamps stand, the display says PAUSED, the palette's cycles go on.

### 64.3 An image of attract

Once a FRAME (with the ball at every refresh it is still once a frame, on
field 0: the show's pace is the half-refresh one of `ATTRACT.md` at either
rate), in place of `ffe_play` and `ffe_camera`, in the rule's order:

1. **The clock** `[ffa_at]` goes up one.
2. **The view** (`ffa_cam`): leaving for a game, THE MOVE below; else a rest
   counts down; else one step of `FFP_CAM1`'s first speed (`FFPC_S`: VGA 2,
   CGA 2, Hercules 4 lines - one scroll row on every card, with the fine
   scroll or without, section 65), and at
   `FFP_TOP` or `FFP_MAXLINE` the view stands on it, turns and rests
   `(FFP_FPS + 1) / 2` frames (18, 15, 13). On entry the view is left where
   it is and goes up - or, at the top already, rests and goes down.
3. **The lamps** (`ffa_lamps`): two bytes of state a group, a countdown and
   a step. The countdown starts at `period - phase`, so a group steps on the
   images where `image + phase` is a multiple of its period; at a step each
   lamp of the group whose answer changes is DUE (`ffe_due`), exactly as the
   rules' walk asks for it. `[ffe_lit]` and `[ffe_litp]` are "what each lamp
   wants" and "the answer last given" for both sources; in attract
   `ffe_props` makes no walk, so the rules ask nothing.
4. **The display's page** turns every three seconds (`[ffe_msgf]` frames):
   the next of the chunk's pages, one marked `FFAP_WHEN` passed over while
   there is no best score.

No step of the model is taken, `ffe_hide` stands (no ball is drawn), and on
entry every prop that is not a lamp is asked for its first pose - but the
moon, which stands where it is - with any clip, clip waiting and message
dropped.

**What carries the lamps is what carried them in a game.** On the VGA a
lamp is two DAC entries owed to the palette's window (`ffv_lowe`, section
54: 24 lamps fit one window, the rest keep their place for the next); on
the CGA and the Hercules it is a SLOW sprite, the wheel's candidate, told
by `FFV_POSE` after `FFW_PRO` images if the wheel had no time, and at once
when it is out of the view (the picture alone changes). Nothing in a video
module is new. A lamp nobody had time for shows what it showed; its group's
step still counts.

**The entry is spread** (differs from the page, which sets all 44 lamps on
the image attract begins): group `g` is first set on image `FFAG_PAY` of
attract - 1 to 11 for Event Horizon, the tool's cheapest-first order - with
whatever step its countdown has reached. Until then its lamps show what the
game left. So the entry's worst image sets one group (7 lamps at most) and
the show's own 4.

### 64.4 A game begins

- **Any key going down** in attract that has no work of its own (`ffa_keys`,
  98.1; Alt+Enter is the window's and never reaches it; a key held as attract
  begins asks nothing until it has come up and gone down).
- **The view does not cut**: from that frame the pan stops and the view
  goes by the camera's rule 3 (`ffe_zone`, now a routine of its own that
  `ffe_camera` calls too) to the nearest line with the plunger's rest line
  in the zone - `FFP_CAM1`'s top speed that way, the last step whatever is
  left, at once whichever way the pan was going. The lamps and the display
  go on while it travels.
- **The frame the view is there** (`ffa_begin`; the frame of the key, if it
  was there already): `ffe_newgame`, whose full walk gives the lamps back
  to the rules; the frame answers `FFX_NEW`, on which the spine starts the
  table's song from its top; no step in that frame - the next serves ball 1.
- **What is held as a game begins is nobody's until it has come up**
  (`ffa_input`, the last word of `ffe_input`): every bit of the input - the
  plunger's, the flippers', the nudges' - is masked from the frame a game begins,
  in attract or on GAME OVER, until a frame has seen it clear. Space and the
  Down arrow are one bit, as Shift and Z are, so either held keeps it masked.

### 64.5 The display and the music

- The score line is the game's own path: the last game's score, 0 before
  the first. The two lines of words are the page's (`ffa_words` gives
  `ffe_display` a signature with 3 in its high byte; `ffa_text` gives
  `ffe_dline1` the lines): sent when the signature changes, through the
  same `ffe_dcomp` and `FFV_DTEXT` as an objective.
- `ffe_muswant` wants `FFU_ATTR` while attract runs - the song a game that
  is over already asked for, and the song the sound opens with at a launch
  (section 68).

### 64.6 The check, and what attract costs (measured 2026-12-23, MartyPC)

`tests/flipper/ffe10.py` runs the SHIPPED engine, stopped at the end of
every image from the launch's first frame, against the rule worked out on
the host from `sim/attract.json` (not from the engine's bytes): the view's
line, every group's step, what every lamp is asked and what its pose is,
the display's page and the module's text layer, no step of the model, no
ball; every third image the glass - the table at the view's line with each
lamp judged on its own, and on the VGA each lamp's two DAC entries; then a
game asked for with Space held, the plunger under that Space and under the
next press, a last ball left to end, the five seconds, attract by itself,
the best score's page, and Enter. All three cards pass:

| | VGA | CGA | Hercules |
|---|---|---|---|
| images from the launch, then after game over | 480, 440 | 480, 380 | 480, 320 |
| the view | 2 lines an image, 18 at 0 and at 400 | 2, 15 at 0 and at 408 | 4, 13 at 0 and at 624 |
| lamps changed on one image, at most | 4 | 4 | 4 |
| a lamp's pose behind its want, at most | 0 images | 2 | 2 |
| GAME OVER stood | 175 images | 150 | 125 |
| the leave for the plunger (from where the pan was) | 4 images, line 398 | 4, line 404 | 21, line 624 |
| late frames, retraces missed | 0, 0 | 0, 0 | 0, 0 |

**It fails when attract is broken** (five breaks made in `ffattr.inc` and
run on the VGA, each put back): the rest rounded down (17 images) - "the
view is at line 2, the rule's 0" from image 218; a group that never shows
its last step - "group jackpot did not step on image 4"; the plunger's mask
taken out - "the plunger charges (3) under the key that started the game";
four seconds for five - "attract began after 140 images of game over, the
rule's 175"; the best-score page before any game - "the display's words are
0302, the rule's page 0".

**The frame in attract** (`ffe10.py --cost 440`, 448 frames a card, clocks;
the VGA's are floors):

| | VGA | CGA | Hercules |
|---|---|---|---|
| a frame | 136,190 | 159,311 | 187,658 |
| attract's own part (clock, view, lamps asked, queue): mean / worst | 10,498 / 14,751 | 13,451 / 21,256 | 15,490 / 26,105 |
| the palette's window: mean / worst | 6,706 / 7,957 | none | none |
| the rows the pan brings in, before the sync: mean / worst | 256 / 260 | 17,401 / 52,550 | 21,652 / 49,428 |
| lamps written after the sync (`FFV_POSE`'s boxes): mean / worst | none | 5,941 / 26,597 | 13,386 / 46,792 |
| idle, waiting for retraces: mean | 99,503 (73%) | 96,345 (60%) | 118,596 (63%) |
| frames of three refreshes | 0 | 0 | 0 |

The frames with least idle (VGA 16k, CGA 18k, Hercules 24k clocks) are the
ones a page of words turns in. Nothing is shed: the wheel and its
promotion carried every lamp within two images, so `FFAG_PAY` is used for
the entry's spread alone.

**Three things the check found that are not attract's:**

- **A launch's second and third frames are long** (VGA 161k and 85k PIT
  counts against 34k; the same in a game before attract: 178k and 85k on
  the test engine). `ffe10.py` does not judge the first three frames.
- **The wheel shows a lamp a refresh early.** A lamp it commits is on the
  glass while the image before is still shown, so a picture check that
  holds the whole glass to one state (`ffe1.py --look`'s) calls attract's
  images wrong on the CGA; `ffe10.py` judges each lamp's box on its own, as
  `ffe2.py --played` does.
- **A lamp on the view's edge rows can show two poses for one refresh**
  (CGA: 7 of 160 images read in the first pan, 5 of 126 in the second; the
  Hercules none in these runs): the wheel commits to the NEXT image's view,
  so the scroll row the view is about to lose keeps the old pose for the
  refresh the old view is still shown. Two lines of a lamp at the view's
  bottom or top edge, a sixtieth of a second, while the view pans. It is
  the wheel's in a game too; counted by the check, not failed.

### 64.7 640K's attract: a PC left alone (2026-12-23)

The design is `k640/ATTRACT.md`. The player is the engine's, as above; the table's
side is `ffk640t.inc` (300 bytes with its places in the walk) and the show
`k640/kshow.py` makes (10 groups, 332 bytes, four lamps on one image at most).

**The model's own state is dressed up**, so nearly all of it is code a game has
already: as attract begins the model is reset and put at the keyboard
(`FFST_WAIT`), and each leg of the pan gives it the cards of a level - none, the
first of each, the second, the third, and the third in SCREEN SAVER. The look, the
runs that are awake, the slots' light, the bar that blinks, the H and the A that
go down by themselves when nobody is there follow, and the tune's fitting (the
SOUND card's). The step clock is run by hand, four a frame. A leg begins on the
image the view comes to rest at an end. The lamps alone are the show's: `ALAMP`
puts them in `[ffk_lit]`, which each card shows by its own way, and the chips
(numbers from 64) in `[ffs_drops]`, on every card.

**A game waits for the show to be out of the way.** A look is seven images on the
VGA and the chips stand up two an image, so the table resets its model as the view
LEAVES, and asks for 16 images before the game may begin: `[ffa_wait]`, which the
engine counts down at the plunger's line (`ffa_begin`; 0 for Event Horizon, whose
attract is as it was). From the foot of the table a game begins 0.5 to 0.8 s after
Enter.

What went into the engine: `FFAP_OWN`, `[ffa_wait]`, four names on the export
list, and a lamp's number is no longer fenced there but by the table that has it
(Event Horizon's `ffx_alamp`): 32 bytes. `FF_IFACE` is as it was. The displays' pages
are drawn in what a frame has left, as with a ball on the move (`HELD` answers so in
attract): in the engine's own place for a held ball two to seven frames in 1,450
were late.

`tests/flipper/ffe17.py` (`flipper-k640-attract-<card>`, on the shipped engine) holds
it to the rule image by image, and `--games` (`flipper-k640-attract-games-<card>`,
the test engine) begins a game at each leg: 3,000 steps are `ksim.py`'s, over what
the leg and the game before it left, and its first images show no pose, look or
palette entry that a game begun without attract does not. With the look left out of
one leg the first is red, with the reset at the leave taken out the second.

| 6 legs, clocks as the guest has them | VGA | CGA | Hercules |
|---|---|---|---|
| images | 1,308 | 1,314 | 1,014 |
| late | 2 | 0 | 0 |
| a lamp's pose behind its want, at most | (colours) | 3 images | 4 |
| Enter to the game, at the foot; at the top | 17; 32 images | 18; 32 | 20; 37 |

(The CGA and the Hercules lose one or two in some runs: a page's turn, sent on a
clock that is the disk's phase. VGA's are the module's writer going over a page
that is new all over.) Not done: the POST clip as leg 1 begins.

## 65. The fine scroll is on by default, and what it does

The owner (2026-12-23): "we can set smooth/fine scrolling to be the default
too I think; that has worked everywhere I tried it and a smooth scroll is
better than a jerky one."

**The default.** The settings record a disk has none of is made with
`FFY_SET` = `FFS_FINE` (`ffshell.inc`, the one place a default is made: the
spine hands `FFY_SET` to the engine as it is, so the window's box and the
game agree by construction). The box and the S key still turn it off. A
record already saved keeps what it says (`FFY_VER` is not raised: it would
throw the disk's best scores away). The VGA has no fine scroll: its box is
greyed and its module never reads the bit.

**What it did in a game until section 67: nothing that moves.** `ffv_fine` (ff6845.inc)
sets R5 so the picture is drawn lower by the lines of the scroll row not
yet scrolled: `rows' lines - 1 - (line mod rows' lines)`. Every speed of the
DEAD ZONE camera is whole rows on both cards (CGA 2, 4, 8, 16 of 2-line
rows; Hercules 4, 8, 16, 28 of 4-line rows), so the view's line is always a
multiple of a row and R5 never changes: with the option on the whole
picture sits ONE line lower on the CGA and TWO on the Hercules, for the
whole game, and scrolls exactly as it does with the option off. Section
49's "nothing to show" still holds for play.

**Attract's pan is a whole row an image on every card**, fine scroll or not
(the CGA 408 lines in 204 images, 6.8 s; the Hercules 624 in 156, 6.3 s; the
VGA 400 in 200, 5.7 s: `ATTRACT.md`'s). For a day `ffa_cam` panned HALF a row
with the fine scroll on, and the owner found 13 s a pass too slow ("6s is
about right", 2026-12-23): that branch is gone, and `tests/flipper/ffe10.py`
holds the view to a whole row an image.

**The tests.** `ffe1.py`'s `Game.start`, which every older check launches
through, turns the fine scroll off after the launch (they judge the picture
without R5's line or two); `ffe1.py` itself still turns it on for its
fine-scroll images. In play the default is covered by those images, by
`ffe10.py` and since section 67 by `ffe12.py`.

**What would make it show in play.**

- *A slowest speed of half a row*, not built, the camera's speeds being the
  owner's chosen feel (CGA 1 line an image, Hercules 2; or 1
  line on the Hercules). The engine's side is the speeds' table in
  `tools/fftable.py` and the rule's "whole row" rounding in `ffe_zone` and
  step 9; the modules already take any line. It costs nothing a frame (one
  R5 write, 2 `out`s, on an image the view moves) and changes how the
  camera settles: it would creep the last lines where it now stops a row
  short of the zone's edge. The trace of the camera (`ffe2.py --camera`)
  and `sim/CAMERA.md` would change with it.
- *The same speeds, placed every refresh*: built, in an order of its own:
  **section 67**. It is what the option does now, on both cards.

**Probes locked when a game ended are not shown in attract** (section 62
left it open): they are props that are not lamps, so the entry asks their
first pose. `ffe10.py` ends its game with two locked and holds every such
prop to its first pose on every image of attract (Hercules: poses 1, 1, 0
while GAME OVER stood; 0, 0, 0 from the image attract began).

## 66. The help pages

The owner (2026-12-22): "When they hit H, show a set of help screens they can
page through ... draw this rect of the board at this spot on screen and then
text beside/above/below that art". The pages, their items and every byte of
the chunk are the table track's `docs/plans/floppy-flipper/sim/HELP.md`
(written by `sim/ffhelp.py`, which also draws the reference). This section is
where that runs in the game.

### 66.1 Who runs it

**The spine, in a loop of its own** (`flipper.asm` `ff_help`), between two
calls of `FFE_FRAME`. While help is open the engine is not called at all: no
step, no camera, no clip, no message, no attract clock, no wheel - every one
of those moves in `FFE_FRAME` and nowhere else, so "the game stands" needs no
code and cannot be got wrong by a later feature of the frame. (The other
route, attract's "no step, no ball, the view not moved" path inside the
frame, runs the display, the wheel, the rows and the ball's compose over a
screen that is not the table's, and each would have needed its own test.)

- **H going down** opens it, from any state, when the table's file has pages
  (`FFC_HELP`); in a table with none nothing is looked at.
- **Left arrow, Left Shift, Z**: the page before. **Right arrow, Right
  Shift, slash, M**: the page after. They wrap. **H or Esc** shuts it. All on
  the key's going down, off the key map and the typed keys as a frame's are
  (section 22); every other key is read and dropped.
- It opens at the page it was last shut on (`[ff_hpage]`, for a launch).
- **A key pressed under help is nobody's until it has come up**: the keys
  down as help shuts that were not down as it opened are kept out of the
  engine's map, and out of the typed Esc and F that leave, until each is
  seen up (`[ff_hmask]`). A flipper held right through is still held.
- **A lost release never leaves a typed key dead.** The key map is advice
  (SPEC.md 9.7): a key whose break is lost reads as down, and its next press
  is then no edge in the map. A key that is held types again within half a
  second and ten times a second after, so a code typed after 0.77 s with none
  (`FF_SILENT`, 14 ticks) is a press whatever the map says: for help's own
  keys, for H in the game, and for a key left masked at the shut
  (`ff_fresh`). What a held key typed during the disk's read or a page's
  drawing does not count. A Shift types nothing: one whose break is lost
  comes right when it is next pressed and let go, as in a game. So a flipper
  Shift held as help opens, let go under it and its break lost, is up when
  the game goes on until that Shift is tapped; it cannot be told from one
  still held, which has to stay up (a ball may be cradled on it).
  **Met, and not explained:** on MartyPC's VGA H's break was not seen in
  about one run of the check in four, always the same one (the same guest
  clock after it, to the cycle), and in none of 500 random releases or 120
  openings made to look for it. Every break traced reached int 09h, one of
  them 20k clocks late behind a typematic repeat.
- The sound is paused as P pauses it (`fs_pause`) and goes on when help
  shuts, unless P had it paused already.
- The engine loses its H key (`FFS_SLOW`, the scripted path at half speed):
  the setting stays for a host that writes it, the key does not.

### 66.2 Where the code and the bytes are

**The drawing is in each video module** (`apps/flipper/ffhelp.inc`, included
by `ffvga.asm` and `ff6845.inc`): one verb, `FFV_HELP`. A part of its own
would be fetched into a claim, and a Hercules game holds all eight; and the
code needs the module's own picture, poses, start address and palette.

| AH | FFV_HELP |
|---|---|
| `FFHV_OPEN` 0 | DX = the claim that keeps the VGA's memory (0 on the others). The chunk and the glyphs are in the module's room (below). -> CF = 1: not a chunk this build reads, and nothing has been touched; else AL = the pages |
| `FFHV_PAGE` 1 | AL = the page, from 0: drawn |
| `FFHV_SHUT` 2 | everything back, and the cover's map |
| `FFHV_MEND` 3 | the cover's map alone (a read into the room failed) |

**Nothing is kept for help during play but its code and 16 bytes of
directory.** The chunk (`FFC_HELP`, 28, card `FFK_ALL`, stored) is read when H is
pressed, into **the module's room: the cover's fine map** (section 60;
10,368 bytes on the CGA, about 10,100 on the VGA, the Hercules's 16,256: 60.9), which is made from bytes that stay in
memory and is made again when help shuts. The kernel's 760 bytes of glyphs
are copied behind it then too (`OSAPI_FONT_GLYPHS` is legal inside a
bracket, SPEC.md 53.7), and the module's own notes. No claim, on any card.

**The disk.** One read of four clusters each time help opens, so the game's
disk must be in the drive, as it has been since the launch read it. **It is
asked whose disk it is first** (`OSAPI_FILE_HERE`, `OSAPI_FILE_GOTO_QM`): a
file read by itself trusts the volume it knows, and with another floppy in the
drive it read that disk's clusters, and the kernel's read-ahead then kept them
after the right disk was back (met by `ffe11.py`; SPEC.md 18.9.1.1). When the
disk is not ours, or the read fails, help does not open: the display says
`HELP NEEDS THE / GAME DISK` for about three seconds and the game goes on.
Keeping the chunk instead would cost 3.3KB (packed) to 4.4KB of every game on
the card that has 41KB free, to save about a second on a key pressed a few
times.

The room is at a paragraph (`FFM_HROOM` in the module's header) so that the
spine reads the chunk at offset 0 of a segment over it (`OSAPI_SEG`,
`SEG_SUB`, asked once a launch).

### 66.3 The screen, a card

**CGA and Hercules.** A page is written straight to the glass: the ring
cleared, the start address 0, R5 as the mode leaves it. Shutting is
`FFV_SHOW` at the line the view was at, from the picture in RAM, and the
ball's old footprint forgotten, so the next image draws it whole.

**VGA.** A page is 200 lines at line 619, the memory's last (600 until ESCAPEMENT: 116.1), over the compose buffer, the save
areas and the pose store. **All 64,000 bytes of those lines go to one claim,
taken when H is pressed and given back when help shuts.** A VGA game has
about 147KB free on a 640KB machine and six of its eight claims, so the
claim is there; saving the lines whole costs 4KB more for a few seconds than
picking out the poses, and makes "the video memory is what it was" one copy
instead of a list of rectangles. The ball is taken off the table by the box
it already keeps, and the pixels it covered go behind the 64,000 bytes, so
no state of the ball's moves. When the claim cannot be had the display says
`NOT ENOUGH / MEMORY FOR HELP`.
The first page is drawn before the start address moves to it; a later one is
drawn on the glass.

The two routes not taken: reading the two pose bands from the table file
again on shutting is two reads and two unpackings with the player waiting to
play on, and leaves a game with no poses when the disk has gone; building
the page in the table's own lines needs the same save for them.

**The pictures are the table as the card holds it when help opens**
(HELP.md). A prop whose change the VGA still owes to lines out of the view is
shown as those lines are; on the ring cards the picture is brought up to date
first.

### 66.4 The lamps

A page's list lights those lamps and darkens the rest, on every card, through
what already shows a lamp: on the VGA `ffv_posereq` and the palette's window
(two windows, waited for before the page is drawn); on the ring cards the pose
asked for and `ffv_fresh`, which puts it in the picture the page is copied
from. The poses the engine last asked for are kept in the room and asked for
again on shutting, so the engine's belief is never wrong. The table's mood
is lifted and put back the same way (the VGA's 64 colours, the CGA's
intensity, an EGA's palette: 97.6).

**The palette's cycles turn** while a page stands: the spine waits a retrace
and calls `FFV_PAL` with one refresh gone. DAC 240 to 243 take the chunk's four
colours as help opens.

### 66.5 What the engine has

Two refusal lines, the same for every table, and a word the spine sets to show
one (`FFE_NOTEP`, in the engine's header: low byte which, high byte the frames it
stays, counted down by `ffe_display`). A table that draws its displays itself
(640K, section 86) has it over its page, as it has the pause.

### 66.6 The check, and what it costs (measured 2026-12-23, MartyPC)

`tests/flipper/ffe11.py` (rows `flipper-help-*`) runs the shipped engine:
refused with another disk in the drive and, on the VGA, with no memory;
opened from attract, all ten pages forward by each of the four keys and one
back; H, M and H with the map holding each down; opened on a paused ball with Lights Out running; opened with a ball in
flight, four pages back, shut with Esc held. Each page, on the glass and in
the card's memory, is `sim/ffhelp.py`'s own `render()` of the chunk in the
table file, over the table as the card holds it; that table is the plate with
every prop as the engine has it and the page's lamps lit; and after help the
engine's segment (but the keys' map), the game's claims, the cover's map and
the VGA's 262,144 bytes are what they were, the ring cards' picture is the
table as the engine has it, and 58 images of play are right. All three cards
pass.

**It fails when help is broken** (five breaks, each put back): one line of the
VGA's 200 not restored - 80 bytes a plane at line 799; the ball's old footprint
kept on the CGA - no ball under the pause, 18 of 18 images; Esc's mask not
set - the game leaves; the kept poses not asked for again - 834 pixels of the
picture, 58 of 58 images; `FF_SILENT` made endless - M with its last break
lost turns no page.

| guest time (MartyPC; the VGA's are floors) | VGA | CGA | Hercules |
|---|---|---|---|
| H to the first page whole, the drive's motor stopped | 1.36 s | 1.27 s | 1.29 s |
| ...of it the disk: whose it is, then the read | 0.36 + 0.59 | 0.43 + 0.59 | 0.35 + 0.59 |
| ...unpacking 4,440 bytes | 0.05 | 0.05 | 0.05 |
| ...before the page (the VGA: 64,000 bytes kept, two palette windows) | 0.20 | - | - |
| a page drawn, the ten | 0.16 to 0.24 s | 0.20 to 0.29 s | 0.30 to 0.41 s |
| shut: the game's screen back, then the cover's map | 0.22 + 0.07 | 0.15 + 0.07 | 0.26 + 0.10 |

Opened again soon after, the kernel's read-ahead has the sectors and H to the
page is 0.4 to 0.7 s.

**Bytes.** In memory for a whole game: the video module 1,328 more on the VGA,
1,080 on the CGA, 1,116 on the Hercules; the spine 706 and 63 of bss; the
engine's part 100. While help is open: the VGA's claim of 64,384. On the
disk: the chunk 3,256 bytes stored (four clusters), the package 3,494 more.

### 66.7 Not done

- A page turned is seen being drawn, a fifth to two fifths of a second: the
  screen is cleared and filled down. On the VGA it could be drawn out of
  sight only with a second claim.
- A lamp the VGA shows is colours, so every lamp of the table follows the
  page's list; a prop still owed to lines out of the view (a scoop, a
  spinner) may show its last pose in a picture.
- Not run: kern_mega, a real machine, a real card's palette. (86Box: 97.7.) A table with no
  pages is checked by taking Event Horizon's away.

### 66.8 Whose the words are, and 640K's

**Nothing of a table's help is in the package**: `ffhelp.inc` draws what the
chunk says, and every word, picture's place and glyph is in the table's file.
A table's tool answers `help_words()`: the chunk's bytes, or None for a table with
no pages. Event Horizon's are `sim/help.json`; 640K's are made at every build by
`k640/khelp.py`, five pages in 2,176 bytes: the keys, the bus and the cards,
the parts, the drive and its programs, Turbo with the switch and the tilt.

- **Each page has a look of the table's own** (byte 3 of the chunk 2; section 98.2):
  640K's five are MONO, CGA, EGA, VGA and Turbo's, whatever look the game is in.
- Its pages list no lamps: which are lit is its own code's to say, and they stand
  as the game has them.
- The notes behind the chunk keep a pose for each of the 104 sprites a small card
  may have (`FFJ_MAXSPR2`).
- `ffk2.py --pages [card]` holds them to `sim/ffhelp.py`'s own `render()` over the
  table as the card holds it, on the three cards, from a game in MONO, one whose VIDEO
  card has just gone in, Turbo and attract; every colour of the VGA (all but the
  ball's sixteen) and the CGA's glass to the page's look, and to the game's when help
  has shut; and then what `ffe11.py` asks: the claims, the VGA's 262,144 bytes, the
  picture and the engine as they were, and 128 images after it right.

## 67. The scroll in half-steps (CGA, Hercules)

The owner (2026-12-23), of a camera step shown as two: "If we can afford
doing this then yes, we'll do it." At half refresh an image stands for two
refreshes, so a view that moves 2 lines an image moved 2 and stood. Now it
moves 1 and 1, at the same speeds: the CGA's 2 lines as 1 + 1, the
Hercules's 4 as 2 + 2, any larger step halved. The camera's line per image
(section 49) is the same number it was.

### 67.1 What is shown when

Image N's work ends before the rise it is presented at, P(N); the view's line
goes from L(N-1) to L(N), the ball from b(N-1) to b(N).

| refresh | the view's line | the ball |
|---|---|---|
| from P(N) | H = (L(N-1) + L(N)) / 2 | halfway from b(N-1) to b(N) |
| the one after | L(N) | b(N) |

**The half-step is at the image's own present, not at the rise before it.**
Section 65 described the other order - the half line shown at the rise
BETWEEN two images, with the rows it gains written before that rise. Priced
on the replayed game (67.5) it could not be had: the model's steps are not
over in time. Shown at P(N), everything the half-view needs is what the
image has ready anyway, and nothing new has a deadline before the rise. Its
price: **a moving view, and the ball in it, reach their line one refresh
later than before** (17 ms on the CGA, 20 on the Hercules). A view that
stands is as it was, to the refresh.

**The ball needs a second write**, and has one. Left where it was, it would
ride the table for the half-view and come back: on the glass it would move
by half the camera's step against its own way, every refresh, whenever the
view follows it - 4 lines on the CGA and 9 on the Hercules at the mean, 12
and 14 at the most. That is the shake section 8.2 refuses. So the ball too
is drawn twice, at the midpoint (the same frame of the ball, the mean of the
two places it is SHOWN at, which holds the plunger's ride of 58.3) and then
at its place.

### 67.2 Which images

`ffe_half`, before the ball is composed. All of: the fine scroll on
(`FFS_FINE`), half refresh, a ring card, the view moved. Then

- **no ball drawn in this image or the last, or a ball that has not moved
  on the table**: the view alone is halved. One box as before; the ball
  moves with the table, which is where it is. Attract's pan is this case,
  and goes through the same frame with nothing of its own, whatever step it
  has;
- **a ball that moved**, and a step the card halves (`FFK_HMAX` in the card
  block, the largest half-step in lines): both boxes are composed before
  the present, when the clock says there is room: the time since the last
  present, two composes by what the last timed image's took, and
  `FFE_HMARG`, inside two refreshes. When there is not, **the image is shown
  as it always was**: L(N) and b(N) at P(N), one step. The CGA halves every
  step it has. **The Hercules halves all but the chase's 28 lines** (67.5),
  and there the clock is not even read - but on a machine with time to spare (101.5).

**The Fine scroll option turns it on and off on both cards** (the owner,
2026-12-23), and its default is on. Off, no image is halved: every image is
composed and shown by the path that was there before this section, and R5
stays at the mode's own.

### 67.3 The second half, in the next frame's time

`ffe_sec` does what is pending ([ffe_hf]) when the beam allows. It is asked
after the keys, after every second step of the model, before and after the
view's rows, and until nothing is pending before the present (or before
another half-view is asked for):

- **the view** (`FFV_HALF`, CX = 1): L(N)'s start address and R5. The 6845
  takes both at the end of the frame it is showing, so they are written any
  time after the half-view's frame has begun and land together at the next
  one. Nobody waits for a rise. Past the last safe moment they are not
  written at all: the half line stands a second refresh and `FFV_FLIP` sets
  both for the next image;
- **the ball's second box** (CX = 2, AX = the time): after the beam has
  passed its last line in the half-view and before it reaches its first in
  the next refresh - a window of more than half a refresh, which the module
  works out from the box itself when it is composed (`ffv_hwin`). A step is
  5k clocks and a strike 21k, so the looks do not miss it but in a frame
  with 90k of rows; then the box waits until the beam has passed again.

Both looks and writes are made with interrupts off.

### 67.4 In the ring

*(Section 90: rows the ring already holds are not written, and some are written ahead.)*

- The rows of the whole step are written before the present and, past the
  CGA's slack, just after it, as before: the half-view shows none of the
  latter (a step of 8 rows up or 12 down is at most 6 past it, and the
  slack holds 6).
- **The CGA's next rows.** The next image's rows can be written while the
  half-view is still on the glass, and on the CGA (6 rows of slack) they
  can fall on lines it is showing: at the view's foot going up, at its top
  going down. `ffe_rowsw` asks the module (CX = 3) for the count at which
  the beam is past them, less the time of the rows that go first and fall
  on none, and waits for it. The Hercules has 13 rows and never meets it.
- `FFV_BALLC` with `FFG_HALF` clips to the half-view, and with `FFG_BOX2`
  composes into a second pair of buffers, leaving the first pair's boxes to
  `FFV_BALLW`. Both boxes are made from the picture as it is for image N,
  so a flipper's new pose is in both, and the lines owed to the glass are
  paid at P(N) as before.
- The displays' late pass (55) treats the midpoint as a third place of the
  ball. The wheel's candidates already avoid all that lies between two
  places of the ball (19), and the wheel runs after the last image's second
  box is down.
- `FFV_SHOW` forgets a half-view and a second box. Whatever else takes the
  glass while the engine runs calls `ffe_sdrain` first. The help pages (66)
  need not: the engine alone writes what is owed, it does not run while a page
  is up, and shutting help is `FFV_SHOW` - what the engine still has down as
  owed is then the whole line, which is right, and no box.

### 67.5 Measured (2026-12-23, MartyPC)

The replayed game of `ffe2.py --frames`, 768 frames at half refresh, the test
engine; the engine before this section run beside it by the same script.

**The price, before it was built.** The view moves on 348 of the CGA's 768
images and 327 of the Hercules's. With section 65's order (the half-view at
the rise between two images) the rows alone would have made that rise on 84%
and 70% of them, with the ball riding the table; with a second box for the
ball, 50% and 25%.

**Images halved** (three runs a card, the ball's second box with every one):

| step, lines | CGA | Hercules |
|---|---|---|
| 2; 4 | 37 to 38 of 40; 93 to 96 of 98 | -; 39 to 40 of 41 |
| 8 | 89 to 91 of 97 | 54 to 56 of 59 |
| 10, 12 | 15 of 15 | - |
| 16 | 63 to 69 of 97 | 84 to 87 of 92 |
| 20, 24 | 0 to 1 of 1 | 0 of 1 |
| 28 (the chase) | - | not tried: 134 |
| all | 301 to 306 of 348, **87%** | 179 to 181 of 327, **55%**; of the steps below the chase **93%** |

**Late frames of 768:**

| | the engine before | fine scroll on | off |
|---|---|---|---|
| CGA | 2, 2, 2 | 4, 3, 5 | 4, 3, 3 |
| Hercules | 15, 12, 12 | 23, 17, 16 | 18, 12, 15 |

The Hercules's count spreads by six from run to run of one build. Its late
frames are the chase's: seven rows, 56k to 90k clocks, before one wait.
**The chase is left whole because of them**: where it was halved whenever
the clock allowed (17 to 19 images of its 134) the runs gave 26, 19 and 25.

**Clocks a frame**, the mean over all 768: on the CGA 12k less idle (63k
before, 51k now), 7k on the Hercules (67k, 60k): a second compose of 16k and
20k and a second box of 7k, on the images that have them. Off, about 1k on
either card: the looks that find nothing to do. On the VGA, whose frame
only makes those looks, 9 late before and 10 now, one run each.

### 67.6 The check

`python3 tests/flipper/ffe12.py [cga|herc]` replays that game and reads THE
FINISHED FRAME OF EVERY REFRESH: after the present the table from the half
line with the ball halfway, a refresh later the table from the whole line
with the ball at its place, pixel for pixel but for the displays and any
sprite changing pose. Then the option off (no image halved), attract's pan,
and that pan made to go at 16 lines an image, where no step of the model
keeps the CGA's rows from the half-view's lines. 512 images of the game a
card: no torn frame. Attract's pan was read at half rows and at whole rows
an image: every image halved, none wrong.

One thing it counts and does not fail, which the engine before does too
(the Hercules 4 images of 508 in either; the CGA 0 or 1): at a present
the ball's box can be written after the beam, when sprites' lines went
first (52).

**Broken on purpose**: R5 of the whole line in the half-view (7 of 238
frames wrong, by up to 14,000 pixels), the second box written whatever
the beam (19 of 109), the CGA's rows not waited for (4 of 178 in the fast
pan).

**640K too** (`ffk2.py --halves`; a loose thing that moved is judged as a sprite
that changes pose is, and counted, for its lines too can be behind the beam for a
refresh, view standing or not: the same look at every refresh, over its own
game, with the loose things and the second box over them). It needs nothing of its
own: all of this is the engine's and the module's. 248 images a card: halved 57 of
57 steps on the CGA, 38 of 42 on the Hercules (its 21 steps up to 24 lines, and
those where the ball lies on the table), no frame wrong but one of 488 on the CGA
in one run of four, 20 pixels in an image whose work ran past the first rise.

Not judged by eye on a monitor, and not run on a real 6845: that the start
address and R5, written in the middle of a frame, land together at the next
one is what MartyPC does and what the design rests on.

## 68. The launch's song, the lamp pairs and the suite's rows (2026-12-23)

### 68.1 The sound opens with the song wanted

At a launch the spine started the table's song and the first frame cut to the
attract song at the next bar: a bar of the wrong song, every launch.
`FFE_INIT` now answers CL = the song the engine's first frame will want
(`FFU_ATTR` where the game opens in attract; 0FFh, the table's own, in the
test engine and in a table with no attract). The spine puts it in
`[ff_muscur]` and `ff_sndopen` opens with THAT song:

- **`ff_sndwant`** plays `[ff_muscur]`'s song from its top. One that is not
  the table's own is opened as a cut away with the table's song held at its
  top (`[ff_cutin]`, `[fs_hseg]`, `[fs_hord]`), so `ff_music`'s way back
  (`fs_back`) finds it. A song the table left out is the table's own.
- **`ff_sndopen`** (the launch, and N's change of device) ends in
  `ff_sndwant`, so N reopens whatever plays then, not the table's song.
- **`ff_sndsong`** is the table's song: a new game (`FFX_NEW`) alone.
- **U** (`FFX_MUS`) ends in `ff_sndwant` too; while the music is off
  `ff_music` still notes what the state wants.

Checked by `tests/flipper/ffe10.py` on the shipped engine: at the launch,
before the first frame, `[fs_mseg]` is the attract song's and no cut waits;
again after the first pan's images and after an N. With the spine opening the
table's song instead it fails at the launch (the table's song playing, and a
cut waiting in the images after).

### 68.2 Two lamps whose boxes met showed each other lit

On CGA and Hercules a lamp's lit pose is cut from a picture with EVERY lamp
lit, and its dark pose is the plate. Three pairs of lamps had boxes that met
with the other's pixels inside (bonus 3X and 4X, 5X and 6X, the first lock
and the first mode: `sim/props.py`'s `LAMP_SHARED`; its other rows are a
lamp beside a slingshot, a spinner or a scoop, whose box the builder's cut had
already taken clear). `ffv_remark` cannot put that right: whichever of the two
is written last, one has the other's pixels from its lit strip. **Seen on
MartyPC** (`tests/flipper/ffe13.py`, before the fix): with one of a pair lit
and the other dark, the dark one had 19 pixels lit on the CGA (bonus pairs)
and 2 (mode beside lock) - and a multiplier of 3 is exactly 3X lit, 4X dark.

**The fix is in `tools/fftable.py sprites`**, not the engine: in a lamp's lit
pose a pixel inside ANOTHER lamp's rectangle (`lamp_places`: round its two
palette entries on the VGA's plate) and outside its own stays the plate's.
The cut to what a pose changes then takes the two boxes apart, so they leave
`FFJ_PAIR` and are the wheel's. Five strips narrow by a byte or more (and
lose two lines, lock 1's on the CGA); the pose store is 152 bytes smaller on
the CGA and 218 on the Hercules. The VGA's lamps are palette entries and are
unchanged.

`ffe13.py` puts each pair through all four combinations, each lamp changed
last in turn, by attract's own path (the show replaced in the guest by one
group of the two), and holds both lamps' pixels on the finished frame: CGA
and Hercules, 27 changes each, none wrong after the fix.

### 68.3 The checks are suite rows

The checks under `tests/flipper/` are `soak` rows in `tests/suite.py`,
`flipper-<name>-<card>` (`soak -k 'flipper*'`): the picture, the trace, the
played game, the camera, the pause and keys, the states, the clocks, the two
displays, the cover, attract and the lamp pairs. The disks are `wants=`; the
test engine's are `build/fftest/event360.img`, `640k-360.img` and `escape-t720.img`, a
`Makefile` rule that asks
the private tree's own make (`BUILD=build/fftest FFTEST=1`). The rows run
with `FF_NOBUILD=1`, so no script builds under another row. `ffe1.py` and
`ffe2.py --played` now exit 1 on a wrong image (they only printed it), and
`ffe6.py` waits for `ff_unload` on a breakpoint: with `bp_trace` it saw no
hit and said Esc had not left. (`flipper-displays-herc` was red then, `ffe9.py`, section 63;
105.5 mended it. No row is red for a known fault; `flipper-played-herc` can go red at every
refresh, rarely: 105.6.) 640K's are `flipper-k640-*`
(`ffk2.py`: the trace, the played game, its looks, its help pages, its half-steps) and `flipper-turns-herc`
(`ffe14.py`, section 85.3), ESCAPEMENT's `flipper-esc-*`. Section 97's rows came after. Not rows: `ffe7.py`'s `fm` arm, and
`--frames`, `--cost` and `--poses` of either, which measure and judge nothing.

## 70. A second table

640K (`docs/plans/floppy-flipper/k640/`) has its own ball step, held states,
rules, constants, props and events. **There is one engine, and what is 640K's
own is in its table file**: sections 84 and 85. (It was built first as a second
engine in the package, assembled from the same source; that made the package
grow by a table's code and an engine for each table, and is gone.)

| | |
|---|---|
| `ffk640.asm` | the program: names the parts below and the hooks |
| `ffk640a.inc` | 640K's half of `ffabi.inc`: its `FFQ` and `FFO` lists, region ids, states, clips, cards, programs, events 40 to 68 |
| `ffk640.inc` | the step: its patches, the held states, the captive ball, the round bodies, `ffp_ball_step`, `ffp_step`, its reset |
| `ffk640r.inc` | the rules, `ffp_rules` |
| `ffk640d.inc` | the model's state that only it has |
| `ffk640p.inc`, `ffk640v.inc`, `ffk640c.inc` | its half of the frame: the props' walk, the loose things, the lamps, the colours |

Event Horizon's are `ffeh.asm`, `ffeha.inc`, `ffehp.inc`, `ffrules.inc`,
`ffehf.inc` and `ffehd.inc`, on the same terms. 640K has besides `ffk640w.inc` (its
displays, 87), `ffk640s.inc` (88) and `ffk640t.inc` (its attract, 64.7). ESCAPEMENT's, the
third table's, are `ffesc.asm` and `ffesc*.inc` (110 to 116).

## 71. A table's description and its file

### 71.1 A table's description

`tools/fftable.py` builds a table from the NAMES of its own module; another
table is a module that puts its own in their place (`use()`) and calls the
same `build()`. `tools/ffk640.py` is 640K's and `tools/ffesc.py` ESCAPEMENT's (112); its
head says where every input is. Nothing it needs is typed twice: `k640.table.json` and `.bin`,
`ksim.build_constants` for each rate, the art's plates, strips and runs, the
ball's JSON. `clip_blob()` or `attract_chunk()` answering None is a table with
none, and the spine loads one so (no clips' claim). `--build DIR` is where the
table's linked code is.

It refuses a table when the model has a constant the table's code does not
name, or the code names one the model lacks; when an event, state, region id,
clip, card or program has another number there; when a chip is off the grid of
8 by 3; when a strip's rest picture is not the plate; when a run is not one
turning pattern.

### 71.2 What 640K's file has not got

- **No level 1.** `FFC_COLL` #1 is the regions grid alone, 12,000 bytes: a
  claim of 13KB where Event Horizon's is 61KB.
- No lines of words: `FFC_SCENES` #0 is an empty head. #1 is its nine clips and,
  behind them in one chunk, its 58 pages (section 86).

(Its sound was Event Horizon's bank at first; it has its own since section 88. Its attract
is 64.7, its help 66.8, its disks section 1's.)

## 72. 640K's numbers

`FFC_KONST` is 132 words. An array is one name and its words (`FFQA`):
`HEAT_UP`, `PC_LIFT`, `PC_STEP` and the two paths' legs, `[steps, dx, dy]`.
Two are not `build_constants`' own: `STEPS`, as Event Horizon's, and `PARTS0`,
which the tool reads off a fresh `KSim`, because the model types it.

`FFC_PROPS` is 552 bytes, then the door's 420 and ONE chip's 160. The 24 chips
are that patch at 24 places, kept as a row of columns and a column of rows;
the model's tables `col` and `row` follow them.

**The four flippers have their own swings** (`SWING0` to `SWING3`), and the
faces' normals have room for 832 places in all; the tool refuses more.

## 73. 640K's physics

### 73.1 The model is the specification

`ksim.py` is, as `ffsim.py` is Event Horizon's (section 12.1): a routine a
method, a variable a field, no tolerance. `tests/flipper/ffk2.py` plays one
script through both and compares all 28 values of the snapshot, the step count
and the step's own events after every step.

Measured 2026-12-23 on the layout without one-way wires (MartyPC, the scripted
games of `k640/ktrace.py`), its code linked from the table's file:

| | steps | compared | events met |
|---|---|---|---|
| VGA, 140 a second | 60,000 | all the same | 42 of 45 |
| CGA, 120 | 60,000 | all the same | 40 |
| Hercules, 100 | 60,000 | all the same | 41 |

The two seeds of `ktrace.py` between them cross all 45. The same code was
also run under a host 8086 (not in the tree) against 24 more traces of 60,000
steps, eight a rate: all the same.

### 73.2 The state

`ffk640d.inc`. Words, but for the places and the score (32 bits) and the bank
(24). `heat` is unsigned. A place is a pair of dwords, 16.8, wherever it is
kept.

### 73.3 What a step skips

As section 12.5, and:

- **the forces** are behind one compare of the region's id (20 up);
- **the flippers' bands** are their boxes in whole units. The model tests the
  flippers of one band; out of all three nothing is written when the sides
  are 0 already;
- **the door and the bank** are looked at in their own rows, left of their last
  column (`[ffp_sg1]`, `[ffp_sb1]`) - which is 0 with the door open and with no
  chip standing, so nothing is;
- **the region** is not looked up again in the grid's cell the ball was in,
  and only the seven ids that are asked every step (10 to 16) go further.

### 73.4 What it costs

`ffk2.py --cost` beside `ffe2.py --cost`: the same marks, each table's own
script, CPU clocks, mean / 95th / worst. VGA figures are floors.

| | 640K, CGA | Event Horizon, CGA | 640K, VGA | Event Horizon, VGA |
|---|---|---|---|---|
| free flight | 4,329 / 7,937 / 14,740 | 4,485 / 7,223 / 17,163 | 4,263 / 6,949 / 16,310 | 4,393 / 7,254 / 14,688 |
| a wall, a kicker, a chip | 10,599 / 20,642 / 20,790 | 9,931 / 14,148 / 25,071 | 10,768 / 15,135 / 25,597 | 9,930 / 13,788 / 25,192 |
| a flipper struck | 18,143 / 21,319 / 23,966 | 19,451 / 24,649 / 26,728 | 18,635 / 21,724 / 24,182 | 20,282 / 24,695 / 32,430 |
| the ball held | 1,414 / 1,729 / 8,509 | 1,620 / 3,065 / 5,044 | 1,377 / 1,562 / 11,211 | 1,073 / 3,047 / 6,874 |
| every step | 3,542 / 7,978 / 23,966 | 4,876 / 9,044 / 26,728 | 3,576 / 7,551 / 25,597 | 4,529 / 9,044 / 32,430 |

Hercules, 640K alone: every step 3,483 / 8,116 / 22,447.

"Every step" is partly the ball held more of the time (a third of the steps;
2% to 8% in Event Horizon's script); free flight is the fair line, and there
the two are level. The rules are dearer (about 500 clocks a free step against
240: four clocks that run in play are each looked at, where `ffrules.inc` owes
them), the forces and the move cheaper.

## 74. 640K's rules

`ffp_rules` is `krules`, with `relight`, `earn`, `fit`, `program` and `turbo_off`
under it. The step's events are the list, and what the rules raise joins its
end and is read in its turn. The points of a step add up in 32 bits and are
multiplied once. An event's code picks its lines by a table (`ffk_rt`).
`ffk_score` adds to the score and stops it at 9,999,999: the step's points, and the ball's
bonus. A chip knocked out in a tilt earns nothing, but the last one still sets `drop_t`.
Turbo is there too: it scores, heats, and runs the model five steps a frame for four
(section 75).

## 75. The frame

**Turbo is five steps for four**: the rules write `[ffq + FFQ_STEPS]` with
`ffs_turbo`, 5 or 4, and `ffe_play` and the camera read it as they do for any table;
the image Turbo begins in has its four. With an image a refresh the frame's first
has two and its second three. What is seen and not played - the lamps' and props'
clock, the displays' - is told four of the five (`ffk_real`), as in the page. The
display check replays a game through three Turbos, steps and places the same.

- **The ball is drawn** loose, on the bus and stopped by a hold; at the
  keyboard, along a path, in the drive and lost it is not (`ffk_where`). A
  ball that is a signal is still where the camera goes, so the view climbs
  with it.
- **A chip knocked out** is told in the image it goes in, composed with the
  ball's box. **The refill** stands two up an image, a wave across the board.
- The palette turns eight runs, 43 colours, at the art's own times: `packet`,
  `core`, `fan`, `ribbon`, `rippleA`, `rippleB`, `wind`, `sound`. All were awake
  then; section 82 has thirteen, and which card wakes which.

**The glass** (`ffk2.py --played`, `--chips`; the shipped engine, real keys): each
finished frame compared, pixel for pixel, with the plate, every flipper in the
pose the model's place gives it, the chips and the ball.

| at half refresh | VGA | CGA | Hercules |
|---|---|---|---|
| played with the Shifts: images judged / wrong | 399 / 0 | 399 / 0 | 399 / 0 |
| ...frames late, of 400 | 1 | 1 | 3 |
| the bank knocked out and stood up again: judged / wrong | 84 / 0 | 84 / 0 | 84 / 0 |
| load, Enter to the first frame, the engine with it | 16.6 s, 10 reads | 11.8 s, 6 | 13.4 s, 7 |

On the VGA every colour is judged, the turning ones too. At every refresh 3, 6
and 2 of 399 images were wrong, each in a late frame but for two pixels of the
CGA's corner, and most frames of the VGA's run were late, with the ball kept
on the upper flipper.

**The frame** (`ffk2.py --frames`, a replayed game of 768 images at half refresh;
clocks, mean / worst): the model's steps 13.9k / 71k on VGA, 14.2k / 75k on CGA,
17.1k / 74k on Hercules; idle 73k, 102k and 114k in the mean; **3, 0 and 0 frames
late**. The displays, the music and the props are not in those figures. At every
refresh 35, 12 and 74 of 768 are late, and that is Event Horizon's case too
(section 18): the start-up test keeps this machine at half.

## 76. The flippers' poses

The four are the first four sprites on every card, the plate has none of them,
and the chunk says so (`FFJ_FLS`): the modules take as many flippers as the
table names (`[ffv_nfl]`, four at most), Event Horizon's three when it names
none. How the poses are kept is section 80.

## 77. Memory

*(Of 2026-12-23, before 89 to 93: 93.6 and 115.5 have a launch at its most since, and 60.9 what
each table asks for now.)*

Claims of a launch (kern_big, 640KB, MartyPC, 2026-12-23; KB; an owner holds 8
at most). The engine is one claim of 54KB, the same for both tables, kept from
game to game; the rest is by table:

| | VGA | CGA | Hercules |
|---|---|---|---|
| 640K, at the first frame | 235.5 in 5 | 274.5 in 6 | 368.5 in 7 |
| 640K, at most while it loads | 285 | 274.5 | 368.5 |
| Event Horizon, at the first frame | 217 in 5 | 311.5 in 7 | 398.5 in 7 |
| Event Horizon, at most while it loads | 266.5 | 311.5 | 398.5 |

- The displays (sections 86, 87) are 26.5KB of 640K's, 33 on the Hercules: the
  clips 21, the pages 4, a cluster to read them with; on the Hercules they stand
  behind the picture's second band (section 56), which makes one claim more.
- **A 512KB machine has 403KB free at the desktop** (measured, a CGA; a Hercules 405).
  640K asks for 336 there (the engine with it) and has it. A Hercules asks for 430
  and is refused, in the window: "Needs 430K of free memory: has 405K." WITHOUT ITS
  CLIPS IT DOES NOT FIT EITHER: they are 21KB, which leaves claims of 401.5, and a
  table file made so was refused by the heap part way through its load (a launch
  has its load module besides, and the claims are 40KB to 64KB each). So no claim
  is made optional; the refusal stands. Event Horizon asks for 460 on a
  Hercules and has never fitted one.
- The VGA holds a 48KB band buffer while it loads.
- 640K's on the Hercules: the module 44, the collision map with the music 61,
  the regions grid behind the poses and the blur frames 35 and 64, the picture
  in two, the ball 58.
- **A table's file says what it wants** (`FFT_NEED`, a byte a card: `NEEDKB` in
  its tool, the figures above and 6 more). The window's sentence reads that and
  adds the engine's when it is not here yet.
- The table's code costs no claim of its own once it is linked: it is in the
  engine's.

## 78. What was reserved here, and where it was built

| | built in |
|---|---|
| the captive ball, and every other loose thing | 81 |
| the props | 81 |
| the palette a VIDEO card changes | 82 |
| the ball's swap | 83 |
| SCREEN SAVER | 82, 104 |
| attract | 64.7 |

The rows of `FFJ_FL` and `FFJ_BLINK` are in 640K's chunk, empty.

## 79. Not known

- Never run: a real 5150 with a CGA or a Hercules, a real 6845, a real EGA, a real AdLib. An
  EGA, a 5150, an XT, a 286 and a 386 have been run on 86Box (97.6, 97.7, 101.1, 117.5),
  kern_mega under Bochs in part (9).
- What is still open for the game as a whole is
  [plans/FLOPPY-FLIPPER-NEXT.md](plans/FLOPPY-FLIPPER-NEXT.md).

## 80. A flipper kept in bands (VGA)

*(Section 89: the changes are `ffv_clist`'s lists.)*

`apps/flipper/ffband.inc`. The VGA's spare memory is 16,368 addresses; four
flippers in six whole boxes each are 16,400. So a flipper is ONE clean copy of
its box - the plate with no flipper - and, for a pose, only its own bytes in at
most three bands of rows: all four in **8,030 addresses**.

- **A change of pose** is a list `tools/ffk640.py` made for each pair of poses,
  behind the ball's chunk (4.9KB): the rectangles that differ, each whole in
  one of the new pose's bands or clear of them all, where the clean copy has
  it. No byte is in two. 5 rectangles and 280 addresses in the mean.
- **When the glass holds no one pose** (a box of the ball's was patched to a
  pose that was never paid) `ffv_bands` works the rectangles out from the whole
  box. Done so every time it was 14k clocks a change more, and 10 late frames
  of 768 for 3.
- **Under the ball** (`ffv_ppatch`): the clean copy cut to the ball's box and
  the owed lines, then the pose's bands over it, in the buffer - before the
  cover reads the plate back, as section 60 needs.

**The CGA and the Hercules keep whole boxes.** Their store is RAM. The lists
would have been 6.6 and 7.0KB for 8.6 and 13.5KB saved, and a small rectangle
into the ring costs more than the bytes it leaves out.

Event Horizon's table names no bands and its flippers go as they did. With this
in the modules (`ffe2.py --frames`, 768 frames at half refresh, before / after):
late 11 / 9 on VGA, 2 / 2 on CGA, 12 and 13 / 17 and 12 on Hercules;
`--played`: 0 of 359 images wrong at half refresh on VGA and Hercules.

## 81. What moves on 640K (`ffk640v.inc`, `ffloose.inc`)

**The sprites**, in `ffk640a.inc`'s order on every card (`FFKS_*`): four flippers,
24 chips, 13 boxes, two for each of five loose things; and on the CGA and the
Hercules 53 lamps, a box each (the drive has two, on one rule). On the VGA a lamp is a colour (section 82). A
small card may have 104 (`FFJ_MAXSPR2`).

**The play lists.** An event starts one (`ffk_event`): a pose and the steps it
stays, and so on, by the VIDEO card's level; when it has run out, the prop is in
the pose its state has it in. They are data (`FFBK_PLAY`, `KPROPS.md`'s times at
each card's rate). The clock behind them stands through HALT.

**An image has the captive ball if it moved, and then the lamps or one loose
thing, in turn.** Neither when a flipper changes pose in it or the view moves five
lines, for two images at most. A chip out of its socket and the drive's door are
told in the image they happen in; the wheel has the rest.

**A loose thing** (the bug, a card, a part, a chip, the captive ball) has holes, may
be anywhere, and lies over the boxes and under the ball. Its picture is made in a
CELL, table and thing together, and the cell is then a sprite's one picture and
goes the way every sprite's does. `FFV_POSE` with AH = `FFV_LOOSE` asks for one.

- Two sprites a thing: when a move is too far for one cell, the first puts the
  plate back and the second is the new place. They go together, in view or not.
- **VGA.** The cell is copied from the glass, the ball's save area put back under
  it, then the plate kept under the thing's last place. The blit is the ball's.
  16k to 32k clocks.
- **CGA, Hercules.** No loose thing is ever in the RAM picture. The cell is made
  from it, the plate goes back from it, and a row the view gains or a box of the
  ball's, both read from it, has the thing laid over. Put into the picture and
  taken out again, as first built, the captive ball's flight was 45k clocks an
  image on the Hercules; it is about 20k.
- A box that changes pose under a thing has it made again (`ffv_lmeets`). **On the CGA and the Hercules that forgets
  the place a thing moved from in the same image**, and rows of it stay. The captive ball moves as its steps light,
  so its five bytes keep clear of their boxes: `kprops.py` refuses a table where they do not, and `ffk2.py --captive` flies it.

**Room.** VGA: 147 lines of store, and 64 addresses by 72 lines beside the compose
buffer, where the cells and five boxes are (`tools/ffk640.py` places and checks
them). What did not fit, by `KPROPS.md`'s own order: the door's `up1` and `up3`,
the disk's `in1`, the sling's `back`. Hercules: the flippers' whole boxes are
behind the regions grid, in that claim, and the rest behind the blur frames.

**Not there:** the chips do not ride back one by one on the refill; they stand up
two an image. On the VGA a middle flipper changing pose with the glass holding
no one pose of it may take a leg's few pixels off a bug beside it, for as long
as the bug stands there.

**Judged** (`ffk2.py --played 2500 --hand 8`: `kchecks.py`'s player at the guest's
keys, every finished frame against the picture): 2,499 images a card at half
refresh; wrong 1 on VGA, 1 on CGA, 0 on Hercules.

**A defect of Event Horizon's found by it.** `ffv_ppatch` stepped down a store kept
beside the compose buffer by the box's width and not by 80. A ball over such a
prop, its box beginning below the prop's first line, got another line's pixels.

## 82. The palette by state (`ffvpal.inc`, `ffk640c.inc`)

*(Section 89: no colour is copied any more; the first of the two queues is the lamps' alone.)*

What a VIDEO card changes on the VGA: eleven looks (mono, CGA, EGA, VGA, Turbo,
BOOT, SCREEN SAVER for each VIDEO card, tilt), each its art's 64 colours, the
displays' sixteen, thirteen runs awake or asleep, and 98 lamps on or off
(`k640-build.json`, packed by `tools/ffk640.py pal_block` behind the ball's
frames). The table's code tells the module once an image which look, which
runs are awake and how fast, and how lit each lamp is (`FFVP_LOOK`, `FFPL_*`),
with what of it may have changed (`FFPL_NEW`): only that is compared. A real CGA
has two registers a look, written in the retrace (`FFV_CSET`); a Hercules none.

**Two queues.** The 256 entries are 38 groups of 16 colours at most. A group is
made in the engine's time (a run when its step is due, four of the rest an image)
and joins the queue of those to be written; a blanking window writes from the
head of that queue, 48 colours' worth, the ball's own first. So a card's change
goes over the table in some seven images, none waits for ever, and no window is
spent looking.

| what was wrong before (2026-12-23) | why |
|---|---|
| 1 or 2 images of a change with their first lines in the old colours | a window looked at all 38 groups (1.8k clocks) and then wrote 38 colours at 115 clocks: up to 8.5k clocks of a blank of 7.4k |
| Turbo: colours 33 to 63 never the look's | groups were written in a fixed order and the turning runs, due in every image, filled each window before the art |
| 68 late frames of 768 at half refresh (9 with no colours at all) | 18k clocks an image, most of it comparing 118 bytes and looking for what is due |
| 1 to 3 images of 1,200 with the NEXT image's view | not the colours: the VGA takes its start address before the wait, and a blank that began between the two was waited out as another's (`ffe_vrown`: it is the image's own). Event Horizon's frame has the same mend |

- **How late in the blank a window is comes with it** (DX of `FFV_PAL`): an
  interrupt in the wait, a frame that ended inside its blank, or a box at the view's
  top that went first. It then writes fewer, or none.
- **A full image makes no colours** - a long one, a flipper or the view on the
  move, a loose thing's cell - for three images running at most; a run then takes
  the steps it is behind by, so its pace is time's. The lamps are worked out in one
  image and their light in the next.

Measured (MartyPC, floors: a real VGA's port is slower, and the 48 leaves 0.6k
clocks at a present on the slower figure): every look its own on the three cards
(`ffk2.py --looks`), no wrong image in 6,000 played ones, 19 to 23 late frames of
768, the replayed game of `--frames`; the colours are 9k clocks an image.

## 83. Two balls

The VGA holds the bit and the phosphor, a claim each (`FFC_BALL` #1, `FFL_BALL1`),
with the same 128 poles. `FFV_POSE` with AH = `FFV_SKIN` changes the segment the
frames are read from, at an image's edge: place and roll go on. The phosphor while
Turbo is in and through SCREEN SAVER; the change is a flare, and so is a hit. Its
colours go to ember by quarters of the heat. The small cards have the bit alone.

## 84. One engine for every table

**The package holds nothing of any table.** The owner's rule: a disk of tables
grows by a table, not `FLIPPER.O88` by one. What two tables use, or a third
plainly will, is the engine's (`ffeng.asm`, one part); what one table alone does
is in its own file (section 85). No line of the package names a table, and
`tools/ffsize.py` fails the build when a part includes a table's source, or holds
its name or any `.FFT` file's name. All three were broken on purpose and seen to
fail.

| the engine has | from |
|---|---|
| the frame, the clock and the waits, the path and the pole, the wheel, the camera, the keys | `ffeng.asm` |
| the physics' primitives: `move` and its fast way, `bounce`, a flipper struck, moved, its boxes and its faces' normals, the caps, `region`, a patch over the map | `ffphys.inc`, `ffpmac.inc` |
| the model's state that every table has: place, speed, level, state, four flippers, score, clock, region, tilt, the step's events | `ffstate.inc` |
| the displays' director, a clip's start, stop and camera, a line of words with its figures; a step's events as sound, words, clip and song | `ffdisp.inc` |
| attract: the pan, the lamp show's walk, the pages, a game begun | `ffattr.inc` |
| a pose asked for (`ffe_due`), its class, its sprite's box; which lamp flashes | `ffeng.asm` |

The video modules and the shell are ONE of each and take what differs from the
table's own chunks (bands, loose sprites, colours by state, a second ball).

What stays a table's: its ball step's own order and its forces, its held states,
its rules, the walk that says which pose each of its props has, what its words
say. A bumper's or a sling's kick is one shared `bounce` with a table's own
constants. A drop bank is a table's own patches (seven boxes in one, a grid of
24 in the other) behind two hooks.

**What it costs a frame** (MartyPC, half refresh, before and after, on the same
scripts; before = an engine a table, each with its own in line):

| | VGA | CGA | Hercules |
|---|---|---|---|
| Event Horizon: a frame's work, clocks | 75,982 to 76,518 | 90,785 to 90,803 | 114,759 to 115,240 |
| 640K | 92,962 to 93,602 | 70,336 to 71,154 | 89,609 to 90,654 |
| late of 768, Event Horizon | 10 to 11 | 5 to 3 | 15 to 19 |
| late of 768, 640K | 48 to 48 | 3 to 3 | 10 to 10 |

A step: Event Horizon 4,877 to 4,887 clocks, 640K 4,410 to 4,424. The frame is
at worst 1,050 clocks dearer, 0.4% of its two refreshes: a dozen calls through a
word where there was a jump or nothing. (The late counts of one build differ by
as much from run to run.)

## 85. A table's own code, in its file

### 85.1 Linked as it is loaded

A table's program (`ffeh.asm`, `ffk640.asm`) is assembled as if it were the end
of the engine: it calls the engine's routines and reads its words by name, near,
with no table of jumps between. The engine of another day has them at other
addresses, so the file carries **where each such address stands and whose it
is**, and the launch puts the right one there.

- **The names a table may use are a list**, `ffexp.inc`, each known in a file by
  its NUMBER. The list is append-only. Nothing in the engine is at a fixed place:
  it may grow and be put in another order, and a table built before still runs.
- `tools/fftlink.py` FINDS the places; the source says nothing of them. It
  assembles the program three times, each name moved by an amount of its own the
  second and the third; a word that moved says by how much, and so whose it is.
  A word that is made of a name in a way no loader can follow (the difference of
  two, half of one) stops the build and says where.
- Fixups are three kinds - its own address, an engine's, a call to an engine's -
  and take about 1.5 bytes each: 1.8KB for Event Horizon, 1.7KB for 640K.
- The engine's addresses by number (`ffexpt.inc`, made from its map) are in the
  spine, with the launch's code (93.3).

Why not a table of jumps in the engine: a call would be a `jmp` dearer in the
hot path, and the engine's words, which are three quarters of what a table uses,
would each have to stand at a fixed place for ever.

### 85.2 The interface (`fftab.inc`)

The program's image begins with its head: `FF_IFACE`; how many names its engine
had; its bytes and its zeros; flippers; the sizes of its `FFQ` and `FFO`; its
last event; the normals' room; its state to be zeroed; then its hooks, near
pointers, which the engine reads from its own copy (`ffth`). `FFT_HOOKS` in the
program names them all, in order, and the build stops when one is missing.

| asked | hooks |
|---|---|
| at a launch, at a new game | `INIT`, `SETUP`, `RESET`, `NEWGAME` |
| in a step | `STEP`, `CELL`, `DROPQ`, `DROPDN` |
| in an image | `PROPS`, `RIDE`, `WHERE`, `FLIPDN`, `EVENT`, `SFX`, `HELD`, `MUSWANT` |
| by the displays, when `WORDS` is not 0 | `WORDS`, `FIGS`, `FIG`, `PAGEQ`, `PAGE`, `CLIPQ`, `SECS`, `CLIPPL`; the words `CLIPS`, `STAT`; `ASK`, for a table that says its clips and its messages itself (section 86) |
| by attract, when the file has a show | `ABEGIN`, `ALAMP`, `ATARGET` (it keeps BX and SI: the camera's speeds are at SI) |

`FFQ` (the constants) and `FFO` (the props) begin with what the engine reads, at
places every table has (`FFQ_SHARED`, `FFO_SHARED`); a table's own go on from
there, in `FFQ_CAP` and `FFO_CAP` bytes.

**When the interface changes** so that a table built before would not run -
a head word or a hook moved, a shared state, `FFQ` or `FFO` place, a constant of
`ffeqs.inc` a table has built in - `FF_IFACE` moves. A new name at the list's end
does not move it; a hook at the end does, for the head has no word of its own
size (it is 2 since `ASK`). A launch refuses a table of another interface, or one that
uses a name this engine has not got, with "This table wants another version."

### 85.3 Where it goes

The last 34,816 bytes of the engine's part are the table's (`ffe_tab`,
`FFE_TABSZ`):

    ffe_tab   the code, then its zeros (the flippers' faces' normals)
              free
    far end   the head: header, directory, and only this card's small chunks

**The first read takes the head and the code together**: `FFC_CODE` is the first
chunk behind the head, and the header's `FFT_NEED` ends in how many KB the two are
(the window has read it by then; a launch that has not reads the head alone and the
code by itself). The code is unpacked into a claim; the spine's `ffl_v_head`
packs what this card reads of the head to the far end; `ffl_v_link` copies the code
in, links it and refuses what does not fit; the claim is given back. On a CGA's
360KB floppy Event Horizon's first frame is 1.0 s later than with its code in the
engine's part (16.9 s for 15.9, the same quick build of both): 0.8 of it the longer
read, 0.2 the unpacking and the link; with a read of its own it was 1.4. Another table's launch is the same over the last one's, so the
engine is fetched once a sitting. **What a table sets in the engine must be set or
zeroed at every launch**, for the last table's is still there: `FFE_INIT` zeroes
the physics' words (`ffp_z0` to `ffp_z1`) with its own. 640K began with Event
Horizon's `ffp_sg0` until it did. `tests/flipper/ffe14.py` plays Event Horizon,
640K, Event Horizon and 640K on one engine, each held to its model.

### 85.4 Sizes

*(Of 2026-12-23. The files are packed otherwise since 117, and the disks stand at 117.5's
figures. `make flipper` prints the sizes of the day.)*

| | bytes |
|---|---|
| the shared engine, unpacked | 20,400 and the table's room |
| Event Horizon's code | 8,190, about 8,030 as it is in the file with its fixups |
| 640K's | 15,476 (its displays: 5,400; its attract: 300 and a show of 332 in the head); with its head some 1,040 of the table's room are left on the VGA |
| `FLIPPER.O88` | 57,683, for any number of tables (the help pages and the half-steps are 4,600 of it) |
| `EVENTHZN.FFT`, `640K.FFT` | 272,384 and 277,504 (its clips and pages, 18,600; its music, 13,081 unpacked; its code) |
| a 360KB floppy with the package and one table | 326 clusters of 354, or 330 |
| a 1.44MB floppy | the package and FIVE tables of Event Horizon's size (533 clusters each of 2,847) |

A new table adds nothing to the package. `make flipper` prints both.

### 85.5 A second disk of tables: "Reload tables"

The window has a third button, left of Options, **Reload tables** (R). It reads the
tables of the disk that is in the drive NOW, which need have no `FLIPPER.O88`: the game
is opened once and its disk may then go. **It is never grey and never refused** (85.6):
what a disk has is listed, and what a launch then lacks is Play's to say.

**What is kept.** Two things of `FLIPPER.O88` come and go with a game besides the
engine, which stays anyway: the card's video module and the window's own part. They
are kept PACKED, as the file has them, the window's first, in one claim (about 20KB, by card), so what the
button holds is that and the engine (55KB, held anyway once the window has made it
ready: 93.4). A launch unpacks from there what it would fetch (`ff_fetch`, `ff_drop`: a
row that is not kept is `op_fetch`'s as ever). A video module that stood ready goes at the
first press, and none is made ready after it: unpacking one takes a quarter of a second,
and the kept claim may not move while it holds one. The video module and the kept bytes are ONE claim
while a game runs - the claim is grown under the module and cut back after - because
a Hercules launch and a VGA's load hold the eight claims an owner may (5.1). So the
game costs 20KB more, not the 28 of the window's part and not a ninth claim.
At the desktop the claim may move (SPEC.md 66). It goes with the window.

**One press or two on a disk that can be changed** (`OSAPI_VOL_KIND`: not `VK_FIXED`):

1. What is not kept yet is read, off the disk that is in. With the game's own in, the
   window says to change the disk and press again. **The disk may be changed before
   the press** (the owner did, on 2026-12-23, and the old table stayed listed): one with a
   `FLIPPER.O88` of the game's size in its root gives the parts as well, and its tables are
   listed by that same press. A disk is taken for another one, too, when the listed
   table's file is not on it: two disks may have the package in the same clusters. **Any
   other disk's tables are listed all the same**, with nothing kept (it was refused until
   2026-12-24): what the window had made ready plays one of them, and after that Play
   asks for the game's own disk. Whatever disk they came from, the two kept parts are unpacked once
   and added up there and then (`ff_kchk`), so another build's are not kept.
2. The volume is mounted afresh and its tables listed: in the game's folder when it is
   the game's disk, in the ROOT of any other. Every later press is this one alone. The
   selected table's picture and its code follow by themselves (93.4); between the first
   press and this one nothing is read.

On a fixed disk a press reads the folder again and keeps nothing.

**Whose disk it is** (`ff_ishome`): the file the package came from is in the folder it
was opened in, with the first cluster and the size it had then; and, once a press has
been made (`[ff_moved]`), `FLIPPER.CFG` there is the one last read or written (a sum).

**The settings and the scores are the GAME'S disk's**, all tables' in one file
(57.4). They are written only when `ff_ishome` says so, by everyone, pressed or not; with
another disk in they stay in memory and the window says so. They are written at the
press that finds the game's disk again, or at the close. A close with scores that
have nowhere to go is refused ONCE, and says why; the next is let go, and they are
lost. The file holds TWENTY tables' records (it was eight) and, behind them, one table's
picture and needs (93.5) and the rest of each one's three best (95.4): 1,020 bytes. One of
272, 656 or 680 is read still, and written as 1,020. Before a write the disk itself is asked, not what the kernel keeps of it
(`ff_home`), for the window's own reads may have left the motor turning. A new table
takes a free record, else one that is not listed, one with no score first. **The best score
the engine is handed is a RECORD's**: it was the place's in
the list, and another disk's first table began with the last one's best and had it
written to its own record. The table last selected is remembered for the game's
own disk alone.

**No read is believed that another disk could have answered** (a read of a floppy does
not ask whether it is the same one: SPEC.md 18.9.1.3). After a press:

- Play asks first: the drive is stood on afresh, and the table's file is there with the
  size the list had, or the window says its disk is not in.
- Each chunk of a table file has a sum in its directory entry (`FFD_SUM`: its stored
  bytes as words, added), and the head one of its own (`FFT_SUM`). A launch, the VGA's
  picture inside the bracket and the help pages check them. A launch reads chunks a
  group at a time (93.2): each is added up where it was read, in the staging buffer,
  before it is unpacked. So a disk changed while a game loads, and a damaged file, are
  both refused before a byte is used. A game that never saw a press does not add them up,
  but for two: THE HEAD, which has the directory and so every place and claim, and THE
  TABLE'S CODE, which is linked and run, are added up always (`ff_sum1`; no read more).
- The package's own parts have sums too (`ff_psums`, made with the build): one that is
  fetched or unpacked after a press is added up before it is run.
- The window's picture is added up always, pressed or not.
- **What the kernel keeps of the disk's sectors is thrown away** (`ff_afresh`:
  `OSAPI_DSK_CACHE`, nothing and then as it likes) at each press and each Play. It knows
  a disk by its boot sector. One that was put in under a load is read and never
  mounted: with the right disk back, that disk's first tracks came out of the cache,
  and the right table was refused as damaged for as long as they stayed there.

A file that is not a table this build reads is not listed, and the window says there is
one. `FFT_ABI` is what tells another version (`FF_ABI` 14 has the sums).

**What it costs** (2026-12-23, with section 93 in the same launch). Held after a press: 23KB on a VGA, 19.5 on a CGA
and 19 on a Hercules since section 117 (24, 20 and 17.5 before it; the claim is read in 28),
and the engine. In a game: 341.5KB on the VGA, 381.5 on the CGA, 447 on the
Hercules, 640K, the kept bytes and the window's part (not the Hercules's) among them, in 7,
8 and 8 claims. The first press takes 2 to 7 s, as much of the engine as is not here yet;
the others 2, and 5 where scores are written. 640K with no `FLIPPER.O88` in the drive: 22 s on the VGA, 12.3 on
the CGA.

**Held to** `tests/flipper/ffe15.py` (rows `flipper-reload-*`): `flow`, `swapped`, `states`,
`damage`, `scores`, `ready` (93.4), `fixed`, and the VGA's first four on kern_mega under Bochs
(`mega-flipper-reload-*`). Each was seen to fail with what it is about taken out. A
disk is changed by MartyPC's `mount`, which an XT's drive does not announce either.
Not run: a real drive with its door open (a volume that is not FAT stands for it), a
drive with a change line, a second floppy drive, kern_mega on a CGA or a Hercules.

### 85.6 Memory: what is kept is the launch's to take back

The owner, 2026-12-24: *"If we can load in the first place then inherently we should
have enough ram to be able to refresh the table list, and get what we need from a new
table."* The button had been grey wherever a launch AND the 20KB and more it keeps did
not fit together, which on a Hercules was most machines with anything else open.

- **Listing wants nothing.** A press on a disk whose parts are not kept yet keeps them
  where a launch would fit now (`ff_memory`), and lists the tables either way.
- **What is kept counts as free**, as the window's own part does: `ff_memory` adds
  `[ff_kpar]`. `ff_kshed` gives it up a stream at a time, the module's first: it is the
  bigger, and without it the window still comes back. `ff_load` does so BEFORE the table's
  first claim, where the sums say it must (later it would leave its hole among them), and
  `ff_claimp` when a claim is refused all the same.
- **What fits, plays.** The engine and the video module stood where the desktop had left
  them, and a launch with 78KB free in three holes was refused 57. While `ff_load` claims
  (`[ff_free]`) both may move (`ff_loosen`, `ff_slide`; SPEC.md 66): nobody has their
  segments then but the spine's words, for the engine and the module are handed theirs
  in the bracket. They are pinned again after each claim. A second try after a refusal
  does not drop a module that is not kept, once a disk may have been changed.
- **What was given up is wanted again** after the game. The window's part gone and
  another disk in: the window stands bare and says "Put the game's own disk in, and press
  a key"; a key or a press tries again (`ff_shwake`, `ff_shagain`: a `FLIPPER.O88` of the
  game's size, where it was or in the root, and its sum). With it in, the window makes
  the module ready as ever, so the next table plays with no press. The module gone and
  the window here: Play says "Put the game's own disk in, then Reload tables", and that
  press keeps everything again, and writes a score that was waiting (`ff_cfghome`).

A launch of 640K after a press, memory taken by somebody else's pinned claim until so
much was left over what `ff_memory` wants (`flipper-reload-tight-*`):

| to spare | VGA | CGA | Hercules |
|---|---|---|---|
| 20KB | plays; the window comes back | plays; asks for the disk | plays; the window comes back |
| 2 or 3KB | plays; asks for the disk | plays; asks for the disk | plays; asks for the disk |

A module cannot be kept UNPACKED and run again, which would have cost nothing: a game
leaves 7 to 14KB of it changed, code it wrote over itself among them.

## 86. A table that draws its displays itself (`ffpages.inc`, `tools/ffpages.py`)

Event Horizon's displays are the engine's three lines (section 29). 640K's are 58
whole pictures of 64 x 24 dots, of words in two sizes, boxes, bars, pictures and
figures (`k640/clips/kscenes.json`). What is the same for any such table is source
that a table's code includes; the package has only what a module must do.

**The pages are data**, 4,013 bytes behind the clips in their chunk, made from
the JSON by `tools/ffpages.py` (its head has every byte): a page is a list of OPS -
text, box, picture, bar, the bank, the ball, a card slot - what several pages have
is there once, and a picture is stored as it is laid. The tool also draws them back;
`python3 tools/ffpages.py --selfcheck` holds 972 drawings to `kclips.py`'s own.

**A page is drawn in the table's room**, a canvas of 384 bytes, while the old one
stands, and then goes to the module four rows at a time. From then on an op that
shows a figure or blinks is looked at, and drawn again when what it shows is
another: a score by the figures that differ, a bar by the difference, and only the
bytes that were drawn go. Three verbs of `FFV_DTEXT` do that (5, 8, and 7, which
says where the letters are); 6 puts the engine's own layer back for a pause and for
why help is refused. A table's `PAGEQ` ends in `ffg_asked`: when the last text up was the
engine's, the canvas goes to the module again, whole. Large letters that blink are drawn
again every one, for the blink is another shade and not another letter, and are charged so.

**When.** With no ball moving, in the engine's display part, as a line of words. With
one on the move it is `ffe_dlate`'s, in what the frame turned out to have left before
its sync: nothing is asked for before. Each op is given its measured cost and waits
for an image that has it; after 12 images with no time at all one is drawn all the
same. `[ffth + FFTH_ASK]` not 0 says that the table's events are its own and asks it
for the clip a step wants.

| clocks, 4.77 MHz 8088 | median | 95 in 100 |
|---|---|---|
| a page's ops fetched, its canvas dark | 6,100 | 6,600 |
| a line of small words | 7,300 | 10,300 |
| a score, drawn whole / by what differs | 13,600 | 21,200 / about 7,000 |
| a card slot | 5,400 | 5,700 |
| four rows to the module | 6,200 | 6,200 |
| the look at a page that stands | 1,200 and 500 a figure | |

## 87. What 640K's displays show (`ffk640w.inc`)

Ported from the page the owner has played (`k640/page/kpage.js`: `say`, `tickPages`,
`pageNow`, `objective`, `values`): one message up and three that wait, by rank; the
objective and the status page by turns, four seconds and two; Turbo's page by turns
with both; the bus's page with the ball on it; the bonus counting (the ball's memory in
KB: the model counts chips, of 16 each); at the game's end
the score, the new best if it is one, the best. The clock is the model's steps, so a
pause stops it. Turbo does not hurry it: four of its five steps are counted. No best
score comes with the table (95.3).

- **The clips are asked for by `ffs_clip`**, which says which clip a hold is for
  (`k640/MODEL.md` 3): a clip begins with its hold and ends with it, and a lost
  ball's and the game over's at their own last frame. The bus holds the ball for a
  VIDEO card's clip: `ffe_held` answers 2 there, a ball that moves and a clip that
  may play. The view takes a display and the ball's line in together, by section
  43's rule.
- During the launch the bus's page is made ready behind the clip, which ends on its
  picture.
- `640K IS ENOUGH` is under the best score only while that is the table's own
  (`KCLIPS.md`; the page shows it always).

**The check** (`tests/flipper/ffk2.py --displays`, rows `flipper-k640-displays-*`): one
game of 217 s, put where each thing begins, is played key for key by the page's own
scripts (`ffkpage.js`, in node) and by the guest through its real frame. At every
image each dot must be the page's, of now or of one of the last images; the clips
must be the page's frame for frame, and the glass what the module holds.

| 2026-12-23, half refresh | VGA | CGA | Hercules |
|---|---|---|---|
| images; pages met; clips | 7,573; 50; 9 | 6,491; 49; 9 | 5,409; 48; 9 |
| dots all the page's of now | 85% | 93% | 92% |
| ...of the last half second | 99% | 99.8% | 99.9% |
| a clip's frames right | all but two | all | all |
| the glass is the layer's | 364 of 364 | 336 of 337 | 304 of 304 |
| a row in the view waits over half a second, images | 501 (7%) | 22 | 48 |
| late frames in that game, and with the displays dark | 335, 215 | 105, 40 | 83 |
| late frames in `--frames`' game of 768 | 38 (23 before) | 8 | 9 |

### 87.1 Why a page waited, and what gave

A ball cradled on a flipper leaves the VGA 30k clocks an image and was not it. The
waits were in open play with the view moving, a page changing every few seconds:

- **The writer was charged too much.** A row costs 120 clocks a unit on the VGA and
  126 on the Hercules (and its card rows to the glass about as much again); it was
  reckoned at 256 and 512. A score is seven rows that go together, so on a Hercules
  57k clocks left were 112 units where it asks 168, and it never went. The modules
  now take the engine's units at 146 and 292 (`ffv_dbud`), when a dot row is not
  every one of its lines.
- **A group that waits has its turn after half a second** (section 48) only when
  nothing else had been written: the ball on the bus's page and a program's bar are
  rows in every image. Now a call that leaves a group waiting counts as well.
- **The lamps, the loose things and the colours give way** in two images of three
  while a page is being drawn or its rows wait, on the VGA (640K's `ffe_props`).

- **An image that had missed its sync gave the displays nothing** and then sat in the
  wait for the next one, 30k clocks in the mean where most images are late (Turbo,
  the ball in the chips): `ffe_dtime` had no time left to give. It now gives what is
  left to the NEXT rise. The music showed it: with it the VGA had 123 images over half
  a second behind in one run of the game and 465 in another, and 46 to 57 after.

Event Horizon has the first two: its Hercules check's misses went from 16 images to
7 of 1,660, and its late frames from 17 to 14 to 17 of 768 in three runs.

The VGA's figures move from run to run, with where the retrace falls at the start: of eight
runs of the same game on 2026-12-23, 32 to 254 images more than half a second behind,
and in two of them one page passed over in the busiest stretch (every card at its
third level, Turbo on, the ball in the chips). `flipper-k640-displays-vga` allows one.

What is left is the VGA's own: its loose things, props and colours take 25k to 45k
clocks of an image while the view moves, and a page on both displays is 140k.

### 87.2 A whole view wrong for one refresh, in a frame of about 5,000

The VGA alone, both tables, while the view moves. FOUND in two frames of a played game
that `--played` calls wrong (images 366 and 781 of 1,200), every write of the start
address and every wait logged with its clock:

- the address went out, whole, 1,300 clocks before the blank; the wait began 500 before
  the engine would have noticed it, the card displaying;
- `ffe_vrown` read that, and went to `ffe_vr`'s TOP, which waits out "a retrace already
  begun" before it looks for one. Its first read is 130 clocks after the other. The
  blank had begun between the two;
- so the card showed the new view at that blank, the engine waited for the one after,
  and the ball, the sprites and the palette of the old view stood over the new for
  14 ms. That is the flash. The frame was late as well.

It is not a torn address, the line compare or the panning (none is written), nor an
interrupt. Now `ffe_vrown` goes straight to looking for the blank: whatever begins after
its read is the one. The first rise of a half-refresh frame comes that way too, on
every card, and a refresh is not lost there any more. 3 bytes. Twelve played games of
1,200 images after it: none wrong (5 games in 24 had one before).

`tests/flipper/ffe16.py` (`flipper-rise-vga`) enters the wait at every 20 clocks of the last
1,000: before, 8 of 50 were missed, from 586 to 744 clocks out; now none. **Event
Horizon had it as well**: the row is on its disk. The clips `--displays` finds an image
late on the VGA are not this: with it mended they are the same three images of the
game in every run (770, 1802, 2923), a clip's first frame each.

Left: a card that takes the address as blanking BEGINS and not at the sync (a real
PVGA1A) would show the old view for a frame whose address goes out in the last 600
clocks before that. No emulator here is such a card.

## 88. 640K's music and sounds (`ffk640s.inc`, `ffsnd.inc`, `k640/music`)

The bank, the 17 songs and the event map are `k640/music`'s, packed by its own
`kmusic.py` (`tools/ffk640.py sound`): 13,081 bytes behind the first collision map,
where Event Horizon's are (section 14), with 359 of the rider's room left. Nothing in
them was changed. What decides, event by event, is `k640/page/kpage.js`, the page the
owner has heard.

### 88.1 What the sequencer has more (`ffsnd.inc`, any table's)

A bank and songs without them play as before (`ffp4.py --do switch,pause`: no
difference on either arm).

- **Fittings.** `[fs_fit]`, 0 to 3, is read when a pattern is loaded, so a change is
  heard from the next bar and the tune does not stop. A sound part of version 3
  has 16 bytes behind its header, four a fitting: what is added to the lead's
  instrument (of the first nine; bit 7: that instrument always), the bass's, the
  chords', and the channels that play. A song with flag bit 2 has four order
  tables; any other has the channels of its fitting.
- **A song that stands** (`fs_hang`, DX sub-ticks): its clock stops, the lead is held at
  its pitch - struck again if it was between two notes - and effects go on; then
  it goes on from the same place. Not in a sting.
- **An effect for later** (`fs_after`): it plays when the channel is next idle. One
  waits, the last asked for.

`FFE_FRAME` hands the three over: AH the fitting, DI low the effect that waits, DI high
the sub-ticks to stand. Event Horizon's answers are always 0, none, 0.

### 88.2 What 640K asks for

| | |
|---|---|
| the song | a program's from PROGRAM, `kboot` from BOOT, `turnkey` again (where it was held) at PROGEND or the ball's end, `kattract` at the game's |
| the fitting | the SOUND card's level; a new game's is 0 |
| stings | the file's (`FFU_EVM`), and `scard` for a card that is not SOUND's: SOUND's answer is the tune |
| HLT | the tune stands 91 sub-ticks, its clip's 1.67 s |
| a family of effects (`cap0+`, `slot0+7`) | bits 7 and 6 of the pair's priority: the argument, or its low three bits, is added to the effect (`ffk_sfx`) |
| PART | waits for the effect of what earned it |
| the first LAUNCH of a game | the POST's beep instead |
| with no event | an eighth of the bus; the bug's step where it can be seen, in play; the drive's disk and head on its clip's frames 5, and 7, 8, 9, 11, 13, 15; the bonus's count every eight and the last |

A frame has one effect, the highest priority's, the later of two (section 14).
`sfx.map` has a sound for a flipper's key let go, which the page leaves out: it plays,
at the lowest priority, on the AdLib alone (the map gives the speaker none).

### 88.3 Held to

- `tests/flipper/ffk3.py`: the guest's sequencer against `kmusic.py`'s `KSeq`, at 256
  frames of three scripts, both arms: every voice, the clock, the speaker's tone,
  the chip's shadows. No difference.
- `tests/flipper/ffk2.py --sound`: the game of `--displays` (5,409 to 7,573 frames),
  what the engine asks of the sound at every frame against the page. No difference
  but two bus ticks a frame late on the CGA.

A real AdLib and a real 5150's speaker have not played it.

### 88.4 What it costs a frame

The sequencer takes 3,300 to 3,900 clocks a frame in the mean, 12,000 to 13,300 at worst
(the speaker). Late frames, before and with the music: `--frames`' 768, VGA 38 and 43,
CGA 8 and 13, Hercules 9 and 12; `--displays`' game, VGA 335 and 409 of 7,572, CGA 105 and
112 of 6,490, Hercules 83 and 105 of 5,408. A row of a display in the view waited over
half a second in 836 images on the VGA (501 before), 25 on the CGA, 71 on the Hercules;
661 to 766, 25 and 91 with 87.1's last.

## 89. The VGA's picture made cheaper (2026-12-23)

The optimisation pass on `ffvga.asm`, `ffband.inc`, `ffvpal.inc`, `ffloose.inc`'s
VGA half and what the tools write for them. No pixel changed. Two facts of the
8088 are under most of it: REP costs its start each time, so a short copy is
cheaper as so many MOVSBs; and a byte of code is four clocks of fetch, so a
routine that keeps its working in memory pays twice.

### 89.1 The ball (6.6, 36)

- **A roll frame is straight code.** All 128 have one outline, the same disc in
  both tables (`tools/fftable.py DISC`), so `ffv_planes` has its rows as MOVSW
  and MOVSB with one ADD between them. `FFBV_RUNS` is 0 for such a ball; the
  frame's bytes are as they were.
- **Any other shape is rectangles** (`vga_shape`): a blur frame, a loose thing,
  a roll of another outline. For each plane, records of four bytes - where, how
  wide (5 at most), how many rows (16) - each run by a block of straight code
  entered at the row that leaves so many. The tool searches for the cheapest
  cover, draws every shape back and fails the build when it is not the frame.
  `ffv_shinit` turns each record's last word into its code's address once a
  launch, in the chunk's own claim. `FFBV_AREA` says where the records are.

A run was 67 clocks beside its bytes. A roll frame is now about 2.8k clocks with
its set-up (7.4k), a blur frame about 5k (7.6k).

### 89.2 A latch copy (36)

`ffv_pcopy` takes a copy of up to 14 addresses a row as that many MOVSBs and two
ADDs: 18 clocks an address and 8 a row, for REP's 17 and 33. Fourteen blocks of
16 rows, 2.7KB. A wider one goes as before. (MOVSW cannot do it: it reads two
addresses before it writes one, and the latches hold the last read.)

**A flipper's change of pose is a list** (38, 80) that `ffv_clist` runs: eight
bytes a copy, the address of its block among them, built by `fftable.py
change_lists` for both tables and kept behind the ball's chunk (`FFBV_PAIR`).
There may be as many bands of rows as pay. Event Horizon's were in the head,
1,048 bytes that are free now; `FFJR_*` and `FFJ_BYTESV` are gone.

### 89.3 The compose (24, 36, 46)

**The glass under the old ball is never read**, its save area has that.

- *A ball that crawls* - the union is under five rows more than the new box, or
  an address and a row: the union in the compose buffer, made of the old save
  area and the strips round it off the glass; one copy back.
- *One that went further*, the boxes still meeting: the new save area is made of
  the meeting, out of the old one, and strips off the glass; then as section 46.
- *The same box* (a ball held on a flipper that moves): the save area stays.

**What is owed to the glass is looked at once an image** (`ffv_dues`): in the view
or not, and near the ball's two boxes or not. `ffv_ppatch` looks at the near
ones alone; it looked at all, for each of three or four boxes.

### 89.4 The colours

- **640K's are written from where they stand** (82). Each step of a run and each
  group of a look was copied into `[ffv_pal]` for the window to read. A group's
  record (`PG_*`) now has the place of its colours in the ball's segment: a run's
  step moves it, a look sets them all, a window reads there. Lamps are worked out,
  into a part of that segment the block leaves for them: up to six an image as
  they change, a whole look's four groups an image as before. `ffv_psync` brings
  `[ffv_pal]` up to date before the whole DAC is written.
- A run asleep for 468 seconds or more could wake with its time "not yet come"
  for minutes (a clock of 16 bits, compared by sign). It is due at once now.
- **Event Horizon's cycles** (54) have their period, and where in the straight
  code their colours begin, worked out at the launch.

### 89.5 A loose thing's cell (81)

Where the thing stands the glass is not read: what it keeps goes in whole, and
what is beside that comes off the glass.

### 89.6 Measured

MartyPC, the replayed game of `ffe2.py --frames`, half refresh, 768 images, one
run each; the time between the module's own marks, clocks an image, mean / 95th /
mean of the dearest twentieth. Floors, as every VGA figure is.

| | Event Horizon before | now | 640K before | now |
|---|---|---|---|---|
| the compose | 12,085 / 24,496 / 26,843 | 9,238 / 18,904 / 21,356 | 17,237 / 24,241 / 28,913 | 12,350 / 18,180 / 23,111 |
| the write after the sync | 2,532 / 7,240 / 11,673 | 2,403 / 6,649 / 10,516 | 4,299 / 14,792 / 17,535 | 4,080 / 12,998 / 15,093 |
| the colours | 4,069 / 5,564 / 6,075 | 3,898 / 5,377 / 5,738 | 7,972 / 17,403 / 21,631 | 5,031 / 9,985 / 12,919 |
| a loose thing | | | not timed (its mark was never reached) | 2,161 / 15,306 / 21,162 |
| late images | 11 | 7 | 46 | 16 |

By a sampled profile of 512 images, everything in the module but the displays:
22.0k to 17.5k a frame on Event Horizon and 33.5k to 22.3k on 640K; in the
twentieth of the frames with most work 39.8k to 29.5k and 70.5k to 44.4k. Late
images differ by a few from run to run.

**The same picture:** the replayed game stopped every four images on the build
before and on this one, 128 stops a table, and all 192,000 pixels of the table in
video memory compared. Event Horizon: only the displays' rows, and in some runs the
ball's roll frame, which a long image puts off (24). 640K: those, and at two to six
stops the bug or a prop one image further on in the faster build, never at the next
stop but one. Colours: art, displays and lamps the same, every run and cycle seen a
frame of the file's; ten looks written into the guest, Turbo's ball among them, and
help opened and shut: every DAC entry but the turning runs' equal.

| bytes | before | now |
|---|---|---|
| the module | 38,272 | 42,992 (the copies' blocks 2.7KB, their table 450, the shapes' 430) |
| Event Horizon's ball chunk, unpacked / stored | 33,272 / 13,884 | 37,154 / 16,196 |
| 640K's | 57,024 / 22,713 | 59,240 / 23,985 |
| Event Horizon's head | 20,742 | 19,694 |
| `NEEDKB`, VGA: Event Horizon, 640K | 274, 291 | 283, 298 |
| clusters of the 360KB disks' 354 | 327, 329 | 327, 331 |

### 89.7 Tried and not kept

- **No union at all** (the meeting and the strips for every move): a crawling ball
  then takes five to seven small copies, and a call is a dozen addresses' worth.
  640K's compose was 250 clocks dearer in the mean, 700 at the 95th.
- **Two spans a band of rows** in a change of pose: never cheaper, on any pair.
- **A cover line's emptiness tested first** (60): a quarter of the lines under a
  rail hold none, and the other three quarters would pay for the test. What is
  there is a port write of a byte in place of a word.

### 89.8 Left

The compose is spread thin: no routine but the copies and the ball's bytes has
over 5k of a hot frame, and the cover (3k with a blurred ball under a rail) is by
the byte. A real VGA's wait states are not in any figure here; no path writes or
reads more of its memory than before.

## 90. The ring's rows ahead, and a cheaper line (CGA, Hercules; 2026-12-23)

`ff6845.inc`, one call in `ffeng.asm`. The 6845 cards' late frames were peaks: seven
rows before one wait on the Hercules, three flippers' lines after it, while the mean
frame stood 55k clocks in its waits.

### 90.1 The rows the ring holds

The ring has room for `FV_CAP` whole rows, 102 on the CGA and 91 on the Hercules, and
the view is 96 and 78 of them. `[ffv_vlo]` to `[ffv_vhi]` are the rows it HOLDS: in the
ring as the picture has them, with every sprite in the pose it was asked for. The view
is always among them, but for rows left for after the sync (section 7).

- **`FFV_ROWS` writes only rows that are not held.** A view that turns back finds the
  rows it left.
- **Rows ahead** (`ffv_ahead`: `FFV_HALF` with CX = 4, AX = the PIT counts there are).
  The engine's `ffe_ahead` calls it after the displays' late pass, until it answers
  CF = 1 or the sync is `FFE_AHMARG` counts off; the Shifts are sampled between calls
  and in what is left. One thing a call, the first of these there is time for: rows on
  the side the view is going, or on both sides of one that stands (6 and 3 a side); a
  sprite the picture is behind for (19.3); a flipper's spans (90.3); a blur frame's
  outline (90.4). A row on the glass, or about to be, is never written over.
- **What changes a line beside the view cuts the range back** to the view's side of it
  (`ffv_vtrim`): a sprite told or committed, a loose thing's cell, a display's row, the
  ball's old box where the view has left it. A sprite owed when the view moves does so
  for the rows the view leaves (`ffv_leave`). Those rows are written again before they
  show.
- **`FFV_HALF` CX = 3** (67.4) waits only for rows that are still to be written.
- `FFV_SHOW` starts the range at the view alone.

**A Hercules row's sides** are written once, by `FFV_SHOW` (`ffv_sides`). Where row R
goes lies row R - 91 or R + 91, two bytes along, so all but a word a side is blank.

### 90.2 The line

`ffv_wlines` is the one writer of a rectangle: a pose, a cell, the display, the
calibration. A whole row's lines are straight code, one copy for an even width and one
for an odd: about 45 clocks a line beside its bytes, by the instruction count, where it
was about 110. The display's rows go by the bytes that were written (`ffv_dsp`, a span a
card row) and not 32 a line from the first dirty row to the last. The list of sprites
the picture is behind for is walked with two compares an entry, off tables by a sprite's
number.

### 90.3 A flipper's change by the bytes that differ

Section 38 left this out for the ring cards: a row cost too much. With 90.2's it pays.
For each pair of a flipper's poses and each 8 lines of its box, the first byte that
differs and the one past the last. Rest to up, priced on the poses at 18 clocks a byte:

| | whole lines, before | spans |
|---|---|---|
| Event Horizon's lower flippers, CGA / Hercules | 15.2k / 24.6k to 25.8k | 8.3k to 8.8k / 13.4k to 13.6k |
| 640K's middle one, CGA / Hercules | 26.3k / 41.4k | 11.2k / 17.1k |

They are worked out from the poses in the module, in slack, from the first image on (a
second or two, reckoned and not timed); until a pair is there its lines go whole. Nothing is in the table file.

### 90.4 The ball

A frame's rows are few shapes (a word masked, all ball, or empty) in runs. `ffv_blit`
lays a whole, uncovered frame a run at a time by code for its shape (`ffv_ol`; the roll
frames' at `FFV_INIT`, the blur frames' in slack), and the box is filled by straight
rows, a block a width.

### 90.5 Measured (MartyPC)

A replayed game of 512 images at half refresh, sampled about every 1,150 clocks, WITH
THE FINE SCROLL ON as it ships. Work is a frame less its waits and what is done only in
its slack.

| clocks a frame | mean, before / now | the dearest 5%, before / now | late of 512 |
|---|---|---|---|
| Event Horizon, CGA | 111.5k / 103.6k | 162.8k / 157.2k | 7 / 2 |
| Event Horizon, Hercules | 127.8k / 106.0k | 202.2k / 169.3k | 9 / 0 |
| 640K, CGA | 92.0k / 87.1k | 161.4k / 158.5k | 5 / 3 |
| 640K, Hercules | 110.1k / 97.9k | 198.8k / 180.9k | 7 / 5 |

One run each. 640K's work differs by 4.7k with where PRESS ANY KEY's blink stood when
the replay began (`ffk_boxes`); these pairs have it the same. What is left in the late
frames is a strike's steps, and on 640K a chase with three flippers in it.

**Checked** with scripts that are not in the tree, not by the suite's rows: at 704 stops
between images every row held, in the view and beside it, is the picture's, every whole
ball is its frame over the picture, every loose thing its cell. With `ffv_gowes`' cut
left out, 90.1's first build failed it: the check found 506 wrong lines in 640K and 4 in Event Horizon. At 88
images a table and card the view is the engine's before this section, but for sprites
asked for in another pose and loose things elsewhere, and for the displays and the
ball's boxes, which that comparison leaves out.

| | before | now |
|---|---|---|
| the CGA's module, the Hercules's | 35,344, 44,992 | 43,952, 53,824 (with 90.6) |
| the engine | | 64 bytes more |
| `FLIPPER.O88` | 56,397 | 60,077, 3 clusters |
| the launch, CGA / Hercules | 17.6 s / 20.9 s | 17.6 s / 21.4 s |

Over 5KB of a module's 8.5KB is tables that are 0 or FFh on the disk. A launch asks
for 9KB more on those cards (`NEEDKB`). By that arithmetic Event Horizon on a Hercules
has about 32KB free at its first frame, where it had 41KB; not read off the heap.

**Tried, and what it taught.**

- `ffv_ahead` with the wheel's margin, 1,600 counts, and the stale list's walk not
  charged to it: Event Horizon on a Hercules had five late frames of 512 where it had
  had six, and most of the five were its own, a whole refresh lost by a little. The walk is charged, and the margin (2,400) has a timer tick
  in it.
- Bands of 4 lines for the spans: up to a sixth fewer clocks on a step between
  neighbouring poses, none on a stroke, and twice the table. Not built.
- The CGA gains least: its ring has 6 rows over, and a view that moves 8 rows an image
  has no room for one ahead.

Not run: a real 6845, kern_mega. (An EGA: 97.6.)

### 90.6 What is paid behind the beam (2026-12-23)

`ffe2.py herc --played` had 1 or 2 wrong images of 359 at every refresh. The rows held
were right. What was found, by the clocks of every write in the images concerned:

- **A flipper out of the view was gone through band by band** and wrote nothing: 5k to
  6.5k clocks each after the sync, where it had been 1.8k. Two of them held the ball's
  box back until the beam was on it (510 pixels at line 92 of the view). `ffv_glass`
  now leaves a box the view has no line of at once.
- **The owed were paid in the order they were told.** A spinner across the view's top
  waited behind two flippers at its foot and was written with the beam 51 lines down:
  its old pose stood a refresh more. That was so before section 90 too (line 29); the
  image then stayed up two refreshes and the check saw the second. `ffv_gowes` keeps the
  list in the beam's order, by a box's first line, and the spinner is paid 29 lines
  before the view. Loose things stay last, as they were told: a thing's old place is
  put back before its new one is written, and both go over a prop that changed.
- **The bands are held to the lines either pose is on**, so a step between two poses
  near the view's foot writes no line that does not differ.
- **The wheel was told too little** (CGA, half refresh, one image in one run: 16 pixels
  of a spinner). It prices a commit by the calibration (19), which times whole rows,
  and part of a row still went the slow way. The dearest commit seen was 1.61 times
  what it was told, and before section 90 it was 1.23. Part of a row is straight code
  too now, and `FFV_WCAL` does what a commit does beside its lines: 1.07.

| three runs a card | before the repair | now |
|---|---|---|
| Hercules, every refresh, wrong of 359 | 1, 1, 2 | 0, 0, 0 |
| CGA, either rate | not run three times | 0, 0, 0 |

The dearest 5% of frames moved by -2.3k to +0.6k clocks over the four pairs of 90.5, no
more than one build's runs differ.

### 90.7 Spare time that ran past its sync, and a new page's rows (2026-12-23)

Found when 640K's attract (64.7) met this section: ten late frames of 1,314 on the
CGA and twelve of 1,014 on the Hercules, where there had been none, in frames with 35k
clocks to spare.

- **`ffv_fresh` in a frame's spare time stops at the first sprite it has not the time
  for**, and puts it behind the others. It used to price every one that was left:
  attract's lamps change by the dozen out of the view, and the list was 10k to 14k
  clocks past the sync.
- **The rows a display's writer changed are trimmed from the held ones once**
  (`ffv_dtrim`), not a row at a time: about 4k clocks of a page that is new all over,
  which had put one page turn of Event Horizon's attract a refresh late on the CGA.

Late now, one run each: 640K CGA 0, Hercules 1; Event Horizon none on either.

## 91. The step and the tables' code, a second pass (2026-12-23)

What section 12.5 began. Nothing here changes a value of either model.

| the step, CGA, CPU clocks (mean / 95th) | before | now |
|---|---|---|
| Event Horizon: a flipper struck | 19,781 / 24,527 | **14,944** / 18,918 |
| ...a wall, a kicker or a target met | 10,093 / 14,534 | **8,305** / 14,694 |
| 640K: a flipper struck | 18,425 / 21,830 | **14,546** / 18,142 |

On the VGA (floors) a strike is 14,617 from 19,437, and 15,084 from 18,877. The
strikes are the first 150 of the 60,000-step scripts, each timed with the three
steps after it from the state the script leaves; the walls' "before" has the
first of the cuts below in it already. The dearest walls (a kicker's, a slingshot's)
have not moved: they go the long way still, by way of the short one's front.

### 91.1 The step

- **A flipper that has stopped is not run** (`ffp_flippers_move`). At rest was
  passed over before; held up at its swing's end was not, and that is a ball
  cradled. A flipper whose step left it at an end, still, stays so until its key
  changes, and a tilt is a key let go.
- **The hit is in registers from end to end** (`ffp_flipper_hitb`): the normal in
  BP and DI, the velocity off the surface in BX and CX. The angle's cosine and
  sine are kept for the place. A ball further from the centre line than the
  thickest part of the flipper is off its face with no multiply (the taper is
  never under 0). The ball is put off the face before its velocity is worked
  out, where the model does it after: neither reads the other.
- **The grip is an addition**: `FRIC_N` is 2 or 3 on every card.
- **The grip's second normal speed is seldom worked out.** The model takes
  `r14(v . n)` again after the bounce. It is `vn - j` but for the roundings: with
  |1 - n^2| at most 1.52e-4 over all 1,972 normals the engine can hold, and |j|
  not over 8,500, never more than 2 away. So the shift's answer is the same
  unless its operand is within 6 of a multiple of 128; there, and past 8,500, the
  two products are made (one strike in five).
- **The speed limit** works on the two sizes and puts the signs back once. After
  a capped strike the step's own limit has nothing to do and is not run.
- **A strike's event runs no rules**: neither table has a line for it. Event
  Horizon's clocks are owed one step more, 640K's are counted as ever.
- **The ball's own place** after it was put off a face is looked up as a move's is
  (`ffp_look`), and the region comes from the same cell.
- **The usual wall** (`ffp_mhit`): a resting contact, or a bounce off plain wall, is
  reflected and let go in registers, its place written once. A kicker, rubber, and
  a leave that is not free go on in `ffp_move`.
- **One compare, `[ffp_vlim]`**, says that a speed has no drag to lose, is in the
  limit and moves whole.
- **Event Horizon's own**: its flippers asked in line; the floor's six cases by a
  table (`FFX_CASES` of a region's class); the gate's columns are none while it is
  open, so a ball in the lane goes the short way.

### 91.2 The image

- **640K looked an event up in three lists** (27, 11 and 11 long); a strike is an
  event a step and is in one of them, for its flare. By the event's code now
  (`ffkw_event.tab`, `ffk_event.by`), made by the assembler from the same lines.
- **640K's boxes**: while a play list runs, only the boxes that have one.
- **A pull of the plunger was a full walk of every prop and lamp in every image**:
  the charge was in the quiet walk's hash. Whether there is one is there now.

### 91.3 What a frame has of it

The physics and the tables' code together, clocks a frame of a replayed game (512
images at half refresh, sampled), and the mean of the dearest 25:

| | mean, before | now | the dearest, before | now |
|---|---|---|---|---|
| Event Horizon, VGA | 30.9k | 21.6k | 56.8k | 35.6k |
| ...CGA | 30.1k | 22.3k | 47.5k | 29.3k |
| ...Hercules | 30.9k | 22.3k | 38.6k | 25.8k |
| 640K, VGA | 30.2k | 22.7k | 58.2k | 36.4k |
| ...CGA | 24.6k | 21.4k | 43.0k | 30.6k |
| ...Hercules | 32.5k | 22.0k | 44.0k | 26.6k |

The dearest frames are not the same frames in both runs. 640K's figures move by
3k to 4k from run to run on their own: the test engine's new game does not tell
the props' clock, and a list of the keyboard's can then run for minutes.

**Bytes**: the engine 592 more; Event Horizon's code 296, 640K's 200.

### 91.4 How it was held to the models

On the host, by an 8086 emulator running the linked engine's own bytes out of a
dump of the guest's memory (not in the tree): both scripts of 60,000 steps on the
three cards, every value of every step; then this build and the one before it side
by side from 6,000 random balls a run - in and near the flippers' boxes, any speed
to the limit, flippers part way, keys changing, a tilt - for eight steps each,
every word of the model the same (Event Horizon's four clocks less what is owed),
with some 500 strikes a run; the events' two routines for every code; the boxes
over 10,080 images a card and Event Horizon's walk over 11,200. The harness was
broken on purpose once (`FRIC_N` 3 for 2) and said so at step 1,158.

### 91.5 Not kept, and proposals

- Eight-bit products and tables of products: the operands are 12 to 14 bits, and
  two 8-bit multiplies cost what one of 16 does (by the instruction count).
- Velocities kept four times over, to round a product with one addition: about 45
  clocks a product by the instruction count, and it overflows for a ball struck twice in a step.
- `FP_MFAST` is as it was: twelve words read and written, all of them wanted.

For the MODELS (none is made): the grip taken from `vn - j` as it stands (350
clocks a strike on average, what the one in five costs now, and some 140 bytes; over
random strikes a speed differs, by 1, in one of 230 with `FRIC_N` 2 and one of 150
with 3); one strike a frame for a ball that lies on a flipper
(section 12.5's list has the others).

## 92. The frame round the model (2026-12-23)

`ffeng.asm`, `ffdisp.inc`. What every frame pays whatever happens in it, and two
budgets. Sections 89, 90, 91 and 93 are the same round's: the VGA's module, the ring
cards', the step, the launch.

### 92.1 The round, measured

The replayed games of `ffe2.py --frames` and `ffk2.py --frames`, 768 frames, MartyPC,
the engine before the round and after it, one run each; the VGA's figures are floors.
Every script of all twelve runs ended where the model has it.

| late frames of 768 | Event Horizon, VGA | CGA | Hercules | 640K, VGA | CGA | Hercules |
|---|---|---|---|---|---|---|
| half refresh, as this machine plays, before / now | 11 / 2 | 3 / 0 | 19 / 0 | 42 / 5 | 12 / 1 | 11 / 0 |
| every refresh | 250 / 37 | 260 / 87 | 279 / 107 | 526 / 184 | 173 / 70 | 186 / 99 |

Work is a frame less its waits and what is done in them, by a profile of 512 frames at
half refresh (`FFS_FINE` off), taken before the blur's repair in 92.2:

| clocks a frame, before / now | mean | the dearest 5% |
|---|---|---|
| Event Horizon, VGA | 81.7k / 69.4k | 134.9k / 120.9k |
| ...CGA | 99.7k / 81.4k | 152.7k / 126.8k |
| ...Hercules | 118.2k / 87.4k | 186.7k / 154.7k |
| 640K, VGA | 90.4k / 75.6k | 157.7k / 128.0k |
| ...CGA | 83.3k / 73.4k | 154.4k / 134.3k |
| ...Hercules | 108.8k / 85.5k | 198.9k / 166.6k |

A ball at every refresh still does not hold on a 4.77 MHz machine, and section 17's test
still kept it at half: its piece of arithmetic took 20,352 counts (20,357 before). (101 is
the test now, and says the same.)

### 92.2 The pole by shears (`ffe_turn`)

The ball's turn was twelve 16-bit products, a direction, a sine and a cosine, about 4.5k
clocks, to pick one of 128 frames. It is THREE SHEARS now: xy += z v/16,
z -= xy.v/8, xy += z v/16, v the travel in whole units - six 8-bit products on the pole's
high bytes, and no direction at all. A travel over 5 is made in halves. Back to length 1
by one Newton step, six 8-bit products more, every eighth turn and after each long one.
About 1.3k clocks an image in the mean.

Held on the host to an exact rotation, 18,000 turns a speed: wrong by 0.7 of a degree in
the mean at a travel of 5, 1.5 at 10, 4.1 at 15; the frames stand some 18 degrees apart.
The length stays within 3% of 1.

- The travel's length, which also picks the blur frame, is `ffp_limit.m`'s: it takes the
  two SIZES with the greater in AX, and answers in BX. For a day it was handed the signed
  travel and read in AX: any travel to the left was the top speed, one straight up or
  down was none (the owner: the "super fast" ball "even when it is barely moving").
  `tests/flipper/ffroll.py` (`flipper-roll-<card>`) holds speed, blur, direction and turn
  to the model's travel on every image: the turn is 0.4 to 0.9 of a degree out in the
  mean, 8.9 at most.
- While a blur frame shows, the pole is on no glass and is not turned.
- A long image (section 24) does not turn it, and that image's turn is not made up.
- The scripted path turns by the same routine; its segments' cosines are read by nobody.

### 92.3 The normals fill in the waits

`ffp_nfill` (section 37) is asked once a round of `ffe_kwait` and not once an image. The
table is full sooner and no frame's work pays for it.

### 92.4 Keys

A key map that is the last frame's word for word - most frames - has no edge in it, and
the model's input is the last one: one compare of eight words for thirty-one tests.

The first map after a launch always counts as new (`ffa_init`): attract holds the start
keys for down until it has looked at a map, and with none looked at the first Enter,
R or Space of the sitting did nothing.

### 92.5 The camera

A ball in play, in the zone, at a |vy| no faster than `[ffe_vth]` (the slower of the two
speeds it is chased at, less what five steps an image and 1.3 lines a unit make of it):
steps 4 to 9 of the rule all say no step, so none is looked at. `ffe2.py --camera` holds
every image to the rule.

### 92.6 The display's words

In play they are looked at every other frame, unless a step had an event, something is
owed, a note or attract is up, or a message is in its last frame. A mode's seconds can
be a frame late.

### 92.7 The reserve under a pulled plunger

Section 43 gives the display all but a quarter of the reserve when no ball moves. A ball
on a plunger that is being pulled is drawn lower each image, and its compose is 20k to
30k clocks on the VGA: four of eleven late frames of 768 were these. It is half then.

A frame's rows can now come before the half-view's frame has begun (`FFE_HOPEN`, 14.8k
clocks after the present), so before anyone may show the last image's whole line
(67.3); and once `FFV_ROWS` has the new image's, that is the line `FFV_HALF` shows. The
half line stood a second refresh, or the new view came one early: 2 images of 239 on the
scripted path. `ffe_rowsw` waits for it now, ahead of the rows.

### 92.8 Built, measured and taken out: a step ahead

The next image's first step was made in this one's wait, on keys read there, when 36k
clocks were left: an idle frame lending to a strike's. With the old step it took Event
Horizon's late frames on the VGA from 7 to 4. On the merged tree it changed none on any
card (3 and 3, 0 and 0, 0 and 3 of 512), and a key pressed in the last 9 ms before a
frame reached one step in four late. A second step ahead bought nothing at any time.

### 92.9 What is left

- The late frames of the VGA: three or four strikes in a frame with a flipper's
  pose under the ball, and now and then a call of the displays' late pass that takes
  twice what it was given (2 of 1,200 calls: not explained).
- The sequencer, 6k clocks a frame in the mean with the kernel's tone calls. It steps
  once or twice a frame, so there is nothing to batch.

| free memory in play, KB, 640KB machines | VGA | CGA | Hercules |
|---|---|---|---|
| before / now | 129 / 80.5 | 102 / 68 | 53 / 48.5 |

27.5KB of the VGA's and the CGA's is the window's part, which stays for the way back and
goes when a launch wants the room (93).

## 93. A launch in half the time (2026-12-23)

What a player waits for on a 360KB floppy: the window, Enter to the first
frame, and the window again after a game. Measured on MartyPC by stopping at
every int 13h call. Sections 89 to 92 are other rounds'.

### 93.1 What a read costs

A launch's reads took 13.8 of the VGA's 22.1 s. **A call costs its sectors, nine
to a turn of the disk (200 ms), and one turn more**: the next cylinder's first
sector passes while the BIOS is still stepping the head and waiting for it to
settle. So 18 sectors are 590 ms, 9 are 390 and 2 are 200 to 350. What a launch
pays for is calls. Reads were a chunk each, so nearly every chunk began and
ended inside a cylinder: 42 calls on the VGA for 365 sectors, where 21 would do.

Section 39 merged reads and saved one call of thirty, and concluded that the
seams were not where the time was. It merged four pairs whose chunks were still
laid a kilobyte apart, in a file whose cylinders it did not look at.

### 93.2 Groups

**What a card reads one after another is one read** (`tools/fftable.py grouped`,
`flipper.asm ff_groups`). Chunks that lie in the file with not a byte between them
are a GROUP. It is read to the END of one staging buffer and each chunk is
unpacked from there to where it lives. The buffer is the ring cards' picture's own
claim, whose chunk is the group's last and is unpacked in its place; the VGA's is
65,024 bytes, and goes back when the table is in VRAM. A chunk that is unpacked at
the buffer's front must end no later than its own packed bytes do, so it covers
nothing still to come; the tool holds every group to that and to the buffer's
size, and finds the fewest groups.

| | VGA | CGA | Hercules |
|---|---|---|---|
| Event Horizon: reads after the head, before / now | 10 / 4 | 6 / 2 | 7 / 2 |
| 640K | 11 / 5 | 6 / 2 | 7 / 3 |
| int 13h calls of a whole launch, Event Horizon | 42 / 26 | 26 / 20 | 29 / 23 |

- The file: the head and the code; the VGA's ball; what every card reads; the
  Hercules's; the VGA's bands; the CGA's. So the chunks in common are one run with
  the VGA's ball before them and one with the Hercules's behind. A group may begin
  inside a cluster. A card's own of what the others share (640K's second map, the
  Hercules's) makes the others' a copy each, 714 bytes.
- **The VGA's ball is read on the desktop**, its bands in the bracket: the module
  wants the cover, which rides the ball's chunk, before it takes the mode.
- A group begins on a cylinder where that takes one off its read, six clusters a
  file at most (`SPARE`). It counts from the file's start, which is a cylinder's
  on the 360KB disks `make flipperdisk` writes. A disk the files are copied to
  loads as well, a call or two slower.
- A long group is read 18KB at a time, so that the bar moves.
- A page's end (64KB) inside the buffer cuts a read in two, and the second half waits a
  turn. A group whose chunks are all unpacked elsewhere lies clear of it where it can.
- Claims are the unpacked size and no more: the kilobyte each had for its read is
  gone.

### 93.3 The frames' shifts, and the load module

**The four shifts of the ball's frames** (section 6.7) are made in registers
(`ffload.inc ffl_four`): a row is held in AX, BX and DX and turned two bits a copy.
It was a byte at a time ORed into memory, 850 clocks a row a copy on the CGA; 230
now. 1.74 s became 0.48 on the CGA, 2.80 became 0.5 on the Hercules.

**The load module is the spine's** (`ffload.inc`, near routines `ffl_*`). As a part
it was 0.4 s of every launch for 1.2KB, and one of the eight claims an owner may
hold. The spine's image is 1.8KB bigger with all of this section in it.

*(Its parts are packed as the tables are now: section 117.)*
**The package is LZ4**, not LZB: 7 clusters more on the disk, and unpacking the
engine and a video module is 0.55 s where it was 1.55.

### 93.4 What is ready before Enter

`WC_ONTIMER` (`ffshell.inc ff_ontimer`) takes one step every 0.4 s: the picture; the
engine; the card's video module; the selected table's head and code, linked; the
settings where a name is new. After a game and after another table is picked it
begins again at the engine. A step is a second or two in which the window answers
nothing, so one begins only when the pointer has stood still since the last
look, nothing was pressed, our window is in front, and a launch would not be
refused for memory. All steps take about 9 s. Enter in the middle waits for the
step at hand and finds done what is done. `ff_load` calls the same three routines,
so a launch without them is the same launch.

**Whose disk they read** (85.5). Nobody pressed for these reads and a hand may be at the
drive, so each step asks first, of the disk itself (`ff_afresh`): the game's own for the
package's parts (`ff_home`), the selected table's for its code (`ff_there1`). What comes is
added up before it is used, pressed or not (`[ff_bg]`; `ff_psums` for the parts). A step
that meets another disk, or a wrong byte, keeps nothing, says nothing and reads no more;
the launch is left all of it, and then asks the drive afresh (`[ff_doubt]`).

**A table made ready is used only while it is the one in the drive** (`ff_still`): its
file is there, by name and size, asked of the disk itself, and the sum of its head on the
disk is the one in hand - the head has every chunk's in it. If not, the launch reads the
head as if nothing were ready. It costs a ready launch 0.5 s or so. A press of "Reload
tables" forgets what was ready, whichever disk is in. A hard disk is not asked: there a
table replaced while it stands ready is refused once as damaged, and that forgets it too (`ff_launch`).

`python3 tests/flipper/ffe15.py --only ready` (rows `flipper-reload-ready-*`) changes the disk
at the first int 13h call of each of those reads, for one with the same names and for
one with none, puts a wrong byte in each, and changes the disk behind a table that
stands ready, at once and later, for another and for another build of itself.

What it holds: 125KB while the window stands with a VGA, 126 with a CGA, 136 with a
Hercules, where the shell alone was 28 (83 after the first game). Nothing of the
table's own memory is claimed before Enter: a package's claim cannot be one the
kernel may take back.

`[ff_tabin]` says whose code stands linked, by its record. A game writes among it, so `ff_main`
clears it.

A table read this way is kept only when its head has the name the list has for it: a
disk changed during the read can hold another table on the same sectors, whole and
with its sums right (a floppy with `640K.FFT` alone, in Event Horizon's place).

### 93.5 The window after a game

The shell's part stays through a game. A claim that is refused - the ninth, or
for want of memory - takes it and asks again (`ff_claimp`). A Hercules launch has
eight claims of its own and gives it up first. Where it stayed, `ff_shback` takes
the score inside the bracket and the kernel's own repaint of the desktop draws the
face: nothing is read. Where it did not, the face comes back without its picture
and the picture after it. A better score is written with the face already up.

The window opens before its picture is read, and the settings keep where ONE table's
picture is and what a launch of it takes, the table's the window opens on (`FFY_PICR`,
`_PICN`, `_PICE`, 24 bytes behind the records), so that opening costs no read of its head. A
picture whose bytes do not add up to its entry's sum is looked for afresh, once.

### 93.6 Memory

KB, both tables' launches at their most, without the kernel's own caches; "before" is
the build this began from, "now" with sections 89 to 91's modules, 4 to 9KB bigger:

| | VGA | CGA | Hercules |
|---|---|---|---|
| Event Horizon, before / now | 321.5 / 369 | 365.5 / 398.5 | 452 / 457 |
| ...of it the shell's part, which goes if it must | 0 / 28 | 0 / 28 | 0 / 0 |
| 640K | 339 / 383.5 | 328.5 / 361.5 | 422.5 / 427.5 |

`NEEDKB` is these less the engine and the shell, and 6 (60.9 has the three tables' now). After a press of "Reload tables"
the kept bytes come on top (85.5), in the video module's claim.

### 93.7 Measured

Guest seconds, MartyPC, a 360KB floppy; the VGA's unpacking and upload are floors.
"At once" is Enter as the window comes up, "ready" after 24 s in it, both with the
disk asked for as section 85.5 wants it. Ready was 0.5 to 1.2 s less before that.

| Enter to the first frame | before | at once | ready |
|---|---|---|---|
| Event Horizon, VGA | 22.2 | 19.7 | **15.2** |
| CGA | 17.1 | 13.9 | **9.0** |
| Hercules | 20.3 | 17.0 | **11.3** |
| 640K, VGA | 23.8 | 21.8 | **16.8** |
| CGA | 15.8 | 13.0 | **7.6** |
| Hercules | 19.8 | 14.6 | **9.2** |

| | VGA | CGA | Hercules |
|---|---|---|---|
| a second launch, Event Horizon | 20.1 / 15.2 | 14.9 / 9.0 | 17.8 / 11.4 |
| Esc to the window, Event Horizon | 3.3 / 0.9 | 3.6 / 0.6 | 2.3 / 2.4 |
| ...640K, with a best score to write | 4.7 / 2.2 | 3.7 / 1.9 | 3.6 / 3.7 |
| the double-click to the window, first opening | 11.5 / 8.4 | 11.6 / 8.9 | 12.0 / 8.7 |
| ...again (about 5 s of each is the pointer's travel) | 9.6 / 7.2 | 9.8 / 6.8 | 10.1 / 6.9 |

(A Hercules's return ends when its settings have been looked at; the face is up sooner.)

| | before | now |
|---|---|---|
| `FLIPPER.O88`, "Reload tables" and sections 89 to 92 in it | 56,397 | 73,500 |
| the 360KB disk with Event Horizon, clusters of 354 | 325 | 341 |
| ...with 640K | 329 | 346 |

Every chunk in memory and all four planes of the VGA's memory were compared at the
first frame with the build before, on all six: the same bytes.

### 93.8 Tried, and not kept

- **Files laid with a gap at each cylinder**, so that the next one's data comes
  when the head is ready: 16 sectors in two turns for 18 in three, a third
  faster on paper. Built. One cluster's gap is 38 ms and the BIOS's wait for the
  head with the kernel's 20 ms between calls is longer: every read lost the turn
  all the same, and had fewer sectors. Two clusters' gap would do, for a sixth, and
  wants 66 clusters a disk has not got.
- **LZB for the table**: 3KB off a band of the VGA's and about 0.2 s of reading,
  for 0.4 s more of unpacking.
- **Another order of the art**: by columns the CGA's and the Hercules's pictures
  pack 1.3KB to 2.9KB smaller, each band, and turning them back costs what the
  read saves. By differences between rows everything packs worse.
- **The VGA's upload** is at the floor of its loop, 26.6 clocks a byte. Writing
  through chain-4 and closing the planes up by latch copies would be about half,
  and rests on where a card's chain-4 puts a byte, which clones differ in. Not
  built.

### 93.9 Not done

- Not run: a real machine. (86Box: 117.5. kern_mega: 9.)
- With no press made, a disk changed while Enter's own load runs is met as it always was:
  by a chunk that will not unpack.

## 94. The Singularity: Event Horizon's finale

What the third lock begins. `sim/RULES.md` ("The Singularity") is the rule in words and
`ffsim.py` the specification; this is what the engine and the cards do with it.

### 94.1 The state

Three words of the model, in `ffehd.inc`:

| word | |
|---|---|
| `ffs_fin` | 0: no finale. 1 to 3: the probe in play, or the next to be let go. 4: its total is on show |
| `ffs_fin_v` (dword) | what the open hole pays now; at 4, the total |
| `ffs_fin_s0` (dword) | the score as the third lock found it |

`locks` stays 3 at the third lock and goes to 2, 1 and 0 as a probe is let go, so the
sprites of 62 leave one by one with no code of their own. The other words the finale
moves are ones there were. No state is new: the beat between two probes and the total
are `FFST_DRAINED` with a timer (`FIN_T`, `FIN_TOT`), so everything that asks "does a
ball move" is right already. `FFST_DRAINED` no longer means that a serve follows:
**ask `ffs_fin` first** (0, or 4: a serve).

- **One event is new**, `FFEV_FINALE` (40, Event Horizon's own: `ffeha.inc`). Its
  argument: 0 the total begins; 1 to 3 that probe is let go; 4 the ramp, 5 and 6 the
  left and the right orbit, 7 HORIZON, 8 the hole. 4 to 8 come with `FFEV_JACKPOT` (3, or
  4 for the hole), which has the sound and the lamp's flash.
- **A probe's fall** (`ffp_free`): from the hole's place, 20 pixels apart and 20 lines
  under it. `FREE_VY`, `FREE_VX`, and `HOLE_COOL` as after an eject.
- One ball is live at a time, as ever.

- **The ball served after a lock has no tilt on it**: `ffp_held` clears `tilted` and `tilt_m`
  as the drain does, when `hole_serve` lets the next ball go.

### 94.2 What is seen

*Dark* is the third lock's hold and the beat after it: `ffs_fin` 1 and no ball in play.

| | the VGA | the CGA | the Hercules |
|---|---|---|---|
| the third lock's hold (3.0 s) | the disk's colours turn BACKWARDS, three times as fast, and fade to 3/16; the table is dark (the mood of 32); no lamp but HORIZON's standing targets | the disk turns by its poses; the mood; no lamp | the disk turns; no lamp |
| the beat (1.5 s) | the disk comes up in the finale's own colours | it turns | it turns |
| a probe in play | those colours, still backwards; the table lit; the lit shots and the hole's ring blink | the table lit; the disk stands; the lamps and ring blink | the same |
| the next beats, and the hole's hold | the same | the disk turns | the disk turns |
| the total (4 s) | the table's own colours come up, turning their own way | the disk stands | the disk stands |

- **The disk's poses on the CGA and the Hercules** are new (94.4): neither had any. They
  are run only while no ball moves, which is when the view is by the hole and the frame
  has time: a turn in play would be a pose of a kilobyte every few images under a ball.
- **The camera, between two probes,** goes to line 200 and not to the hole's own, 300: the
  dead zone's rule then stops a view that comes up from the drain with the upper display
  whole in it, which says which probe is next, and the locked probes in it too. With 300 it
  stopped at 250, where no display is.
- The displays: an objective with the probe's number and what the hole pays, GET READY
  between two, a message at each jackpot, the total. The upper line is the score, as ever.
- The song is `msingul` from the third lock to the serve after the total, with stings
  over it: 23 s of the model's clock was one pass of it and could end in the finale.

### 94.3 A cycle told what to do: `FFVP_CYC`

`FFV_PAL` with AL = `FFVP_CYC` (83h) and ES:SI = a record of six bytes (`FFCY_*`), at
any time but inside a window. The cycle's turn, its period in refreshes, how bright its
colours are (0 to 16 sixteenths), and where in ES its colours are (3 bytes each; 0: the
file's own). Any table may use it; one that does not pays a compare in a window that is
not a frame's first.

The module makes the cycle's doubled run again and changes nothing of its clock
(54): the step that is due is due when it was, and goes to the DAC by the same writes.
So a cycle never stops for it, and a fade is a call a level. The engine's side is
`ffe_disk`, asked once a frame; with no finale that is one compare.

### 94.4 The disk's poses (CGA, Hercules)

The disk's index is the phase of a three-armed spiral, so a pose is the plate with the
index moved on: `sim/props.py` makes two, 11 and 5 of the 16, a third of the run apart, in
the order that turns it backwards. The bright arms alone, 56 pixels by 44 lines (the rim is
an even tone on both cards). A driver of its own, `FFJK_DISK` (11): its poses in turn,
seven a second by the model's clock, while the Singularity runs and no ball moves; it
counts as a struck prop does, so the quiet walk of 19 looks at it and at little else. Its
box holds the ring's and the probes', which the module puts back over it (16.3); the ring
is still while it turns.

### 94.5 What it is held to

- `sim/checks.py` (p): each probe's fall at 140, 120, 100 and 70 steps a second, and the rule.
- `tests/flipper/ffstg_fin.py`, played by `ffstage.py` (97) in the guest and the model
  together: whole finales that meet every argument of the event, the third lock in Time
  Dilation, each jackpot with the hole at its most, a tilt, the total's key. Every word of
  the model and every event, after every step, on the three cards.
- `tests/flipper/fffin.py` (rows `flipper-finale-*`): a finale through the real frame, stopped
  in fifteen places: the model's values, the glass against the picture, the lamps, the mood,
  the disk's pose and the DAC's sixteen entries, the words, the song, a display whole in the
  view between two probes; and the late frames.

## 95. The bonus counted out, high scores, and the options

Three things every table has from the engine and the window. A
table does nothing for any of them but say `[ffe_balls]` where it said 3.

### 95.1 Where the code is

**In the engine** (`ffhigh.inc`, included by `ffeng.asm`), resident. The other two places
were weighed:

- *A part fetched when a game ends.* A Hercules launch holds eight claims of the eight an
  owner may (5.1), so there is none for it; and the disk in the drive when a game ends
  need not be the game's (85.5).
- *The window.* It is not here on a Hercules (93.5), and the entry belongs on the
  table's own display.

What it costs an ordinary image: one compare in `ffe_keys` and one where the display's
words are looked at, both of `[ffn_on]`.

### 95.2 The bonus counted out

- **Begun by** a ball's end: the event whose record in the table's words is "the message
  comes down" (0FEh). `FFTH_FIG` says the bonus (`FFWC_BONUS`) and the multiplier
  (`FFWC_MULT`). Nothing to count: nothing is shown. A table that draws its own displays
  (`FFTH_ASK`: 640K) is never asked: it counts on a page of its own.
- **Shown:** `BALL n OVER`, and under it `BONUS`, what is left of the ball's own points,
  and `Xn`. The score above climbs by those points times n. At the end the second line
  is the whole bonus.
- **The clock is the model's steps**: a quarter of a second to read it, twelve ticks a
  second, 16 ticks at most (a tick is 100 points or as many hundreds as that takes), and
  the total until 2.4 s. The hold is the model's `BONUS_T` as it was, 2.5 s, so the trace
  is the same (D6). A pause stops it.
- **It is presentation.** The model's score has the bonus in it from the drain; the
  display shows it less what is not counted yet.
- A tick is `FFSO_BONUS` ("BONUS_TICK" of `sfx.map`).
- **Hurried** by a flipper or the plunger: the model ends the hold (half a second in), and
  the score is then whole at once. After the last ball there is no hold, so the engine
  ends the count itself on such a key.
- The last ball's is counted too: `GAME OVER` waits for it.

### 95.3 The three best

**In the engine** `ffe_hs` is three records of 7 bytes, best first: the score, three
letters. The spine writes them before `FFE_INIT` and reads them after the game
(`FFE_HSP`, a word more in the engine's header; `[ffn_on]` is the byte behind them). So
the engine knows the third best, and the spine need not know there was an entry.
`[ffe_hi]`, the best score a table shows, starts as the first of them; no table
brings one of its own. (640K did, 640,000: the window said NO SCORE YET until a game was
over and BEST 640,000 after it, which the owner took for a fault, on 2026-12-24. Its page of
the best says 640K IS ENOUGH from 640,000 up instead, and is not shown while there is no score.)

**When a game ends** its score is held to the three. A better one goes in at its place
AT ONCE, with the last name given (or A), so that a player who leaves in the middle of
the entry keeps the score. Then, the bonus counted and no clip showing:

    A B C              the letters, big; the one being chosen blinks
    ENTER INITIALS
    1ST   1,234,567

| key | does |
|---|---|
| a Shift, the left and right arrows, `/` | the letter before, the letter after; held, it goes on |
| Space, Down, Enter | takes the letter; the third ends the entry |
| A to Z, 0 to 9 | that letter, and on to the next |
| `<` (in the ring, after the space), Backspace | back a letter |
| Esc | leaves the table, with what is there (a `<` that shows is a space: `ff_shthree`) |

- The ring is A to Z, 0 to 9, a space, `<`.
- **Z and M are letters here**, though they flip in play: a player who types a name must
  get the Z. A typed letter in the third place does not end the entry, so that a finger
  that flips with Z has not given a name.
- 30 s with no key ends it. What is held as it begins is nobody's until it has come up,
  and so is the key that ends it.
- F, H and P are letters while it is up: the spine asks `[ffn_on]` before it leaves for an
  F or opens help.
- A game cannot begin meanwhile, and attract does not count. ANY KEY (98.1) begins one
  a second and a half after the name is done.

**Attract** has one page more, the engine's, after the table's last: the three, best over
the rule. It is up when there is a best score.

    1 ABC 1,234,567
    ----------------
    2 DEF   900,000
    3 GHI   250,000

The top line is of the small letters, in the middle of the rows the score's big ones have: written as rows of
the canvas (`FFV_DTEXT` 5), after the layer was made dark (6), and dark again when the page
goes. A score kept with no name shows `---`.

**The window** shows two in the read-out: the best, with its letters for the word BEST, and
under it the player's own: the last game's score with the letters it was given (LAST
when it is not of the three), or, before a game, the second best (`2ND` when it has no
name). It was the last over the best, so a score with a name that was not the best was
nowhere to be seen, and the owner took it for not kept (2026-12-23). With one score the
last, or the table's name, stands over it. Another disk's tables forget the last score.

### 95.4 The settings file

`FLIPPER.CFG` is 1,020 bytes (680): behind what was there, for each of the twenty tables,
17 bytes (`FFY_HI`): the best's three letters, the second score and its letters, the third
and its. The best score stays in the table's record, so bytes 4 to 20 of `ffe_hs` are the
17 as they lie. A file of 272, 656 or 680 bytes is read as before, its best score with
no name, and written as 1,020. Two sectors, as it was, and in one piece. The spine's block is
340 bytes bigger.

### 95.5 The options

| | values | in `FFY_SET` | in the engine |
|---|---|---|---|
| Five balls a game | off: 3 | `FFYO_BALL5` | `[ffe_balls]`, which a table's rules read (`ffexp.inc`) |
| Tilt | strict, normal, loose | `FFYO_STRICT`, `FFYO_LOOSE` | the card's `TILT_MAX` halved, as it is, or half as much again, once at `FFE_INIT` |
| The arrows flip | off: set 1 | `FFYO_KEYS2` | the map's bits exchanged in `ffe_input` |

The bits are the high four of `FFY_SET`, 0 in every older file. `FFL_SET`'s high byte takes
them to the engine. All off is the model as it was, step for step.

**Tilt.** A nudge adds `TILT_ADD` (3 s of steps) and the meter runs down by one a step.
Normal tilts at the third nudge in 1.9 s; strict at the second in 2.4 s; loose at the
fourth in 1.3 s. 640K warns when a first nudge has not run down, so strict gives it no warning.

**The models** have the same two: `Sim.balls`, 3, and `K["TILT_MAX"]`, which a test may change.

**The keys.** Set 2 is set 1 with the arrows and Z, `/`, M exchanged, after the map is
read: the left and right arrows flip, Z nudges left, `/` and M right. Up nudges up, Space
and Down are the plunger (640K: Turbo), and both Shifts flip, in both. The Shifts'
sampling (27) and the typed keys' latch (22) are before it and know nothing of it.

**What names the keys.** The window's two lines of them follow the box. **The help pages**
are the table's own words, and every table's name them alike; so the spine changes those
words in the chunk it has just read (`ff_hset2`), and no table's page has two sets on it:

| in the file | with set 2 |
|---|---|
| `Left Shift or Z` | `Left Shift or` and the left arrow |
| `Right Shift, / or M` | `Right Shift or` and the right arrow |
| the left, right and up arrows, a space between | `Z / ` and the up arrow |

A page whose words are others is shown as it is; `ffhs.py --options` reads both tables'
pages with set 2 on.

**The page.** Difficulty and Camera are gone, and with them the greyed list. The third column
is the tilt's group of three and the two boxes, six rows, which a CGA's desktop has. Keys: T, G, K.
A box under a group stands apart from it by 6 to 8 rows (`L_OG`), in all three columns: Ball every
refresh and Fine scroll read as two more ways of the dot display (the owner, 2026-12-24).

### 95.6 The checks, and what it takes

`tests/flipper/ffhs.py`, on the shipped engine: the count image by image, both ways of
giving a name, attract's page dot for dot, the window's file, and another boot from that
disk; `--options` the balls, the nudges a tilt takes, both sets of keys and the help
pages' words; `--k640` either of them on 640K. The step traces are as they were.

The TEST engine opens with none of it (`[ffn_auto]` 0), as with attract, so that the checks
written before drive a game as they did. A part may be 65,024 bytes, so it runs 48 steps a
batch (64) and logs 104 bytes of each at most (128): some 1,500 are left.

| bytes, beside the tree it was merged into | |
|---|---|
| the engine | 1,824 more |
| the spine: image, bss (the settings' record) | 166, 341 more |
| so what a game holds, on every card | 2,331 more |
| a table's code: Event Horizon, 640K | under 10 each |
| `FLIPPER.O88`; clusters of a 360KB disk's 354 | 1,895 more; Event Horizon's 350, 640K's 351 |

Late frames of 768 at half refresh, one run each: Event Horizon 3, 0 and 0 on the VGA, the CGA
and the Hercules; 640K 6, 1 and 0.

## 96. The browser page

`docs/flipper-page/index.html`: one page that plays every table, with the game's own models,
art, words, clips, bank and songs. It is checked in. `docs/plans/floppy-flipper/web/` builds it
(`make flipperpage`, on demand; `make flipperpage-check` and the row `flipper-page` say whether it is behind the
tables), and `web/README.md` there says what the page asks of a table, and how
one is added. No part of the game is made from it.

What it takes from here and is held to (`web/webcheck.js`): the models, step for step against
the Python (12, 73); the sequencer, register for register against `tools/ffmusic.py` and
`kmusic.py` (14, 88); which song a state wants (28); the display's words, out of
`tools/fftable.py`'s OBJECTIVES and MESSAGES (29); the clips and the camera that frames them
(30, 43, 49); the skill shot's page (61); the show and the help pages (64, 66), and 640K's, with
its look a leg and a page (64.7, 98.2); the finale (94) when the model has it; the bonus counted out, the three best scores
with initials, the page of them between games, and the options of balls and tilt (95), the displays
dot for dot by `ffhs.py`'s `canvas()`.

Where it differs: it draws at the screen's rate; "Arrows flip" is its first set of keys, and the
game's are the second, and with the first Z, `/` and the Shifts flip too and A, D and W nudge, where the
game's other set (95.5) nudges with Z, `/`, M and Up; the help's first page names the page's own keys; a game
starts by any key; a best score is kept, with no name, from a game left before its end; the last name given is
remembered from one day to the next.

## 97. What the checks reach, and states staged (2026-12-23)

A step trace proves the guest is the model on the steps its script plays. It says
nothing of a rule that no step of it ran, and nobody could see which those were: the
traces' games, 60,000 steps a card, had no tilt and no third lock, none of what Lights
Out, Hawking Radiation and Spaghettification pay, no multiplier above x3; 640K's had no
BOOT and nothing of a tilt's but its message. This section is the list, the scripts that
fill it, and how a state is put into the guest.

### 97.1 The list (`tests/flipper/ffgaps.py`)

Host only, about 40 seconds for both tables and all three step rates. It plays, in the
models, the scripts the rows play - the traces' recorders are read out of `ffe2.py` and
`ffk2.py`, so there is no second copy - and lists what each met:

- **the items**: every event with every argument it can have, every state, mode,
  program, card, multiplier, launch place, clip, and the crossings a rule is about (a
  saved ball that is locked, an award in a tilt, a ball lost while os8088 runs);
- **the conditions**: the models' source is read, and every test of an `if`, a `while`
  and a conditional expression, and each side of an `and` or `or`, is wrapped and its
  answers kept, true and false. A rule somebody adds is on the list with no word here.

Exit 1 when a card's scripts leave something out and `UNMET` has no reason for it, when
a reason there stands for nothing any more, or when a stage does not meet what it claims.
Suite row `flipper-coverage`. (Event Horizon and 640K. ESCAPEMENT is not on the list and has no
staged scripts: what holds it is 113's trace, 114.6 and 115.)

| | on the list | the trace meets (VGA, CGA, Hercules) | with the staged scripts | unmet, each with a reason |
|---|---|---|---|---|
| Event Horizon | 847 | 625, 626, 658 | all but the last column | 24 |
| 640K | 968 | 817, 800, 793 | all but the last column | 20 |

The reasons are of three kinds: a constant that switches a rule another way and is not
turned; a place no ball can be (the map's edges are solid; the captive ball's shaft); a
guard that what stands before it makes needless.

`ffgaps.py --mutants` is the other half: every condition of a model turned round, every
comparison's end moved by one and every number raised by one, a place at a time, and the
staged inputs played again (the CGA's rate, under a minute a table). A change no step
shows is one the guest could have too. Of 873 places in Event Horizon's step 648 are seen,
of 748 in 640K's 646. In `rules()` none is missed; in `krules()` nine, which are the same
rule written another way (a flag of 2 for 1, a limit met exactly). The rest are the
physics': a comparison's end moved by 1/256 of a unit, a sign asked of a 0, and what
97.1's reasons say no ball meets.

### 97.2 Staging (`tests/flipper/ffstage.py`, class `Stage`)

`hold()` stops the test engine between two steps; `put({field: value})` writes the
model's fields, by the model's own names, into the guest's words of the same names
(`ffs_*`, found in the maps); `steps()` plays inputs and gives back the WHOLE state after
each step, or `go()` lets the frame run on from there. No game code is in it: the test
engine logs what a list of places says (`[ffe_tlist]`), and the host writes a list of the
model's two blocks, `ffs_z0` to `ffs_z1` and `ffx_z0` to `ffx_z1`.

What the physics and the rules REMEMBER between steps beside the model's fields is made
to fit the new state, or to know nothing (`Stage.forget`):

| words | set to |
|---|---|
| `ffp_rkey` | 0FFFEh: no cell remembered |
| `ffp_fst`, `ffp_frest`, `ffp_fkeys`, `ffp_fsz` | 0: no flipper known to be still, no side known to be 0 |
| `ffp_wcl` | each stroke's rate, from its cap |
| Event Horizon: `ffp_rc`, `ffp_busy`, `ffp_tleft` and `ffp_tdue0`, `ffp_sg0` | the region's class; 1; the mode's clock, nothing owed; the gate's columns |
| 640K: `ffk_band`, `ffp_sg1`, `ffp_sb1`, `FFQ_STEPS` | the ball's band; the door's and the bank's columns; 4, or 5 in Turbo |

**A word of that kind that somebody adds wants a line there.** A field a model gains is
staged and compared from then on; one the guest has no word for stops the run by name.

### 97.3 The staged scripts

`ffgaps.py`'s `stages_eh` and `stages_k640`, and any `ffstg_*.py` beside them (`TABLE`
and `stages(D)`: a round's own). A stage names what it claims to meet. Its ball is not at
remembered places: `D.aim` looks, in a fixed order, for the first place and speed by a
target from which the event wanted is the first thing that happens, and `D.need` for one
that gives an answer of a condition. A wall that moves moves them.

After every step every word of the model but `hitdrop` is compared (66 values and 84),
clocks that are owed taken as what they stand for, and the step's events in order. Rows
`flipper-staged-*`, `flipper-k640-staged-*`: 304 to 306 states and 31,200 to 52,300 steps, 298
and 15,200 to 17,600. **All the same, on every card and both tables: no fault was found
in either table's rules or physics.**

`ffstage.py --breaks` takes a rule of each stage in the running guest, changes one
instruction of it - a constant by one, a jump the other way - and plays the stage: 27
rules of Event Horizon's and 22 of 640K's, every one seen, and the stages pass again when
it is put back.

`ffe2.py`'s trace compares each step's events too, as 640K's always has.

### 97.4 The refusal

`ffe7.py --only refuse` counted disk reads for six seconds after Enter, and since section
93.5 the window reads its own part back after a refusal. It counts to the answer now, and
says how many reads the window made after it (4). Row `flipper-refuse-cga`.

### 97.5 A whole game

`ffe18.py`, nothing written into the guest: Enter in attract, three balls by keys to the
game's own end, attract by itself, Esc, the score in the window, the best in
`FLIPPER.CFG`, the window opened again. Rows `flipper-whole-game-*` and
`flipper-k640-whole-game-*`. **640K's found a fault**: its attract resets the model, the
score with it, and the spine takes the last game's score from the model when the table is
left; so once attract had begun after a game the window said LAST 0. The row is red where
`ffka_begin` does not keep the two words.

### 97.6 An EGA

The CGA's module had never been run on one. On 86Box's the game played and **the screen
was black from the first frame to Esc**: the module wrote the CRTC's R5, R6 and R7 as a
6845 has them (the vertical adjust, the rows shown, the sync's row), and on an EGA those
are the end of the horizontal retrace, the vertical total and the overflow bits. A
monitor was being given a frame of 964 lines.

The spine tells the module (`FFL_EGA`, by the display's kind: `ff_pick`), and there:

| | a CGA | an EGA |
|---|---|---|
| 96 rows shown, centred | R6 = 96, R7 = 110 | 12h = 191 (the display's end), 10h = 220 and 11h = 2Fh (the sync, five lines sooner: 42 lines before the view, as `FV_B0` has it) |
| the scroll | R12, R13 | the same: with mode 4's mode control the counter's bit 12 is not an address line, so the ring wraps at 4,096 words as a 6845's does |
| the fine scroll | R5 | none: `FFS_FINE` is cleared at a launch, S does nothing, the options grey the box. `[ffv_r5now]` begins at the value asked for, so R5 is never written and an image has no test for it |
| cyan, red, white | 3D8h, 3D9h | the palette's registers 1 to 3 (13h, 14h, 17h; the mode has magenta in 2) |
| Lights Out | 3D9h's bright bit | the same three without theirs (03h, 04h, 07h) |
| on leaving | R5 to R7 put back | nothing: the next mode's set writes every register |

One word at the link block's end; the CGA's module 96 bytes, the spine 38, the engine 16
(S), and nothing in an image: 341 clusters of the 360KB disk as before.
640K's looks by VIDEO card are 3D8h and 3D9h alone and do not show on an EGA: it keeps
cyan, red and white.

86Box, an XT with an EGA: 59 finished frames of the scripted path, the view over the
whole table, against the picture for the guest's state: none wrong, every pixel. Attract,
a game, help, the desktop after it.

### 97.7 86Box: machines never run on before (2026-12-23)

Driven through `tests/flipper`'s own classes with `OS88_EMU=86box` (docs/86BOX.md). On
each: the window, the launch, attract, a game by keys (Enter, Space, both Shifts, S, H,
O, Esc), Lights Out, help, the desktop after it, and 59 finished frames of the scripted
path against the picture for the guest's state. **No timing is claimed: 86Box is not
cycle exact.**

| machine | the picture | the sound engine |
|---|---|---|
| IBM XT, CGA | right by eye | not read |
| IBM XT, EGA | black before 97.6; then 59 of 59 | not read |
| IBM XT, Hercules | right by eye | not read |
| IBM 5150 (1982 BIOS, 256KB and a SixPak), CGA, Sound Blaster 2.0 | 59 of 59 | AdLib open, a song running |
| the same 5150, Hercules | 59 of 59 | AdLib open, a song running |
| AT 286, 16 MHz, OTI-067 VGA, 1.44MB disk | 59 of 59 | not read |
| 386SX, OTI-067 VGA, 1.44MB disk | 59 of 59 | PC speaker, its tone changing |

"The sound engine" is what the guest's own words say it does; nobody listened.

**The Fine scroll cannot be judged there.** 86Box shows a CGA's and a Hercules's frame
from its first displayed line, so what R5 moves is cut off: the glass shows the right rows
with the scroll on, and not whether R5 and the start address land in one frame. That
still rests on MartyPC and wants a real 6845. A Hercules frame of 86Box's has each dot
drawn one wider, dimmed: a comparison has to take that out first.

ESCAPEMENT has been on the XT with the OTI-067 (113.1, 114.7, 115.5) and in the launches of
117.5. **kern_mega** is section 9's.

## 98. Any key, a look a page, and Turbo that pays (2026-12-23)

(94 to 97 are the speed round's.) `FF_IFACE` is as it was; one more name on the export
list, `ffa_down`.

### 98.1 PRESS ANY KEY

The page said so and three keys did it. `ffe_keys` has the keys that went down in a frame
where the map is not the last frame's (92.4): those that have no work of their own
(`ffa_any`: all but Esc, 1, 2, U, P, S, F, H, L, N and Alt) are any key.

- **In attract** one asks for a game.
- **On GAME OVER** one begins a game when the game has been over for a second and a half,
  if it goes down after that: a player still working the flippers as the last ball drains
  sees the score. Enter and R do not wait, as before, not even for the clip.
- **640K's ball at the keyboard** goes for one too (`[ffa_down]`), as on the owner's page;
  its model knows only the flippers' keys and Space.
- Not with Alt held, nor in a pause.
- What is held as the game begins is nobody's until it has come up (64.4), or a Shift
  would have thrown 640K's waiting ball at once. `ffe_newgame` has the map looked at
  anew: attract works out no input, and the one kept for a map that does not change
  was an old one.
- **A tap shorter than a frame** counts at all three places: a typed key's is in the map
  for a frame (22), a Shift's is seen in the waits (27).

`ffe10.py` and `ffe17.py` hold both tables to it (`anykey`): each tap goes down after a
frame has read the keys and up before the next does. With the mask left out both are red.

**The first key pressed after a launch was lost** for a while (92.4's compare; mended there
by `[ffe_kold]` all down at `FFE_INIT`). `ffa_keys`' own last keys are gone: what went down
is worked out of `[ffe_kold]` as the new map replaces it, so there is one memory of the keys.
`ffe10.py --first` and `ffe17.py --first` (`flipper-first-key-*`,
`flipper-k640-first-key-*`): a launch, nothing touched, one press; and the first after
GAME OVER, a pause and help. On the tree before, the launch's is lost on both tables.

### 98.2 The help pages' looks

A chunk with byte 3 = 2 has, at the word at 4, five bytes a page (`FFHL_*`): a look
(`FFPL_LOOK`'s number) and the page's four colours as entries of the VGA's palette, for the
dim shade of a display is black in some looks. On the CGA the look is its two registers
and the words' accent is the look's colour 1, or white in 640 dots of one ink; its Turbo
is its VGA set. A Hercules has no colours and does nothing.

**No picture is seen in another's colours.** A page's screen goes to ground (entry 0,
black in every look but MONO's 000400h) first, then the look goes in whole - some seven
refreshes on the VGA, one write in the retrace on the CGA - and then the page is drawn. As
help shuts, the page goes to ground, the game's look comes back, and only then its view.
The VGA's first page is drawn on the glass now, not before it shows.

The module keeps what the engine last asked of the palette, whole, and asks for it again
with the look changed and the runs held; so each run stands where it was, and the colours
owed as help opened are paid as it shuts, with all the others. The engine is not asked and
is not told. It is the module's own work: a table brings five bytes a page.

`fhp_tick` gave the palette's window a stale DX for how late the blank was, and a group of
sixteen never fitted; it is 0 now.

### 98.3 Turbo

`MODEL.md` "Turbo" has the rule: 12, 16 or 20 seconds of it by the card; full, every shot
pays a quarter until the bar is empty, 30, 38 or 46 seconds of that (`HOT_DN`); switched
off in time it empties in 12. The page `hot` takes turns with the objective until then, and
`turbo` stays up from three quarters of the bar. The trace's scripts are seeds 24 and 43.

### 98.4 Measured, and what is red

On the merged tree (with 89 to 93), MartyPC, one run each:

| late frames | VGA | CGA | Hercules |
|---|---|---|---|
| 640K played by `kchecks.py`'s hand, of 1,200 (0 wrong images on each) | 11 | 6 | 4 |
| 640K, the replayed game at half refresh, of 768 | 7 | 1 | 2 |
| 640K's attract | 2 of 1,308 | 0 of 1,314 | 0 of 1,014 |

| bytes | |
|---|---|
| the engine | 21,152 and a table's room |
| the video modules: VGA, CGA, Hercules | 43,136, 44,080, 53,856 |
| 640K's code | 15,476; of the table's room some 1,040 are left on the VGA, 1,380 on the others |
| `FLIPPER.O88`, `EVENTHZN.FFT`, `640K.FFT` | 73,849, 272,384, 279,552 |
| clusters of a 360KB disk's 354 | Event Horizon's 342, 640K's 349 |

**The last game's score stands through 640K's attract** (`ffka_begin` resets the model and keeps
it): the window says it, LAST, when the table is left from there; it said 0. `ffe17.py` plays it.

**The names a person sees begin with the digits**: `640K.FFT`, `640k-360.img` (they were
`K640.FFT`, `k640-360.img`). Labels, sources and rows keep `k640`. The window lists tables in the
directory's order, so Event Horizon is still first on the disks that have both. The settings go by
the file's name: a best score kept under `K640` is not 640K's any more.

Red then, and not this section's: `flipper-displays-herc` (mended: 105.5).

## 99. A flip with the ball on it (2026-12-23)

The owner, on 86Box's 4.77 MHz 5150 with a VGA: 640K's flippers feel delayed and weak beside the
browser's, mostly with the ball on the flipper; Event Horizon does too with the ball at every
refresh, not without. The speed round had judged by late frames in a replay of 768: few, and it
did not see that they all fall on the flip.

### 99.1 Measured there

`tests/flipper/fffeel.py`: the shipped engine, the ball put on each flipper - lying, rolling,
near the tip, arriving - the key pressed, held or tapped, and nine frames read. On 86Box, 640K
before this section: 12 flips of 16 had a frame of three refreshes, always the SECOND from the
key's (14 of 144). That frame has four steps with the ball struck in each: 48k to 64k clocks of
steps and 12k round them, 25k to 35k before them (the last image's writes and the sound), 40k to
55k after them. It wants 140k to 150k of the VGA's 136k. **And a late frame had the same four
steps**, so the game ran at two thirds of its speed just there: 0.90 to 0.95 over the nine.

### 99.2 The steps are time's

`ffe_play`. The model takes the steps it always took, `FFQ_STEPS` a frame; how many of them an
IMAGE has may now differ by a few.

- **From the third step on, a step of an image with a flipper struck has to fit**: now, plus what
  the last step took, plus what an image needs after its steps, against its present. One that does
  not waits for the next image (`[ffe_owe]`), whose steps are the cheap ones: the ball has left. It is
  seen a quarter of a frame behind for one image.
- **What an image needs after its steps** is measured (`[ffe_need]`): the dearest of late, going an
  eighth of the way to this one's each image; images with a strike keep one of their own. A
  figure over a refresh and a half is not taken.
- **An image that was late is made up for**: half a frame's steps for each refresh over two.
- An image pays three owed steps at most, when they fit, and eight are the most that are owed; the
  rest is lost, as all of it was. A pause owes nothing.
- An image without a strike never puts off its own steps: on the ring cards those images are late
  by their rows, and late and made up for is better than slow.

The scripts of the test engine (`[ffe_tgo]` 3) have the steps they had.

**What waits while a flipper is at work** (`[ffe_hot]`, eight images from a strike): the displays'
turn that was taken "time or not" (`FFE_OWNWAIT`: up to 33k clocks, on 640K's pages); and an image
is long, so props and words wait (24), from three quarters of a refresh. 640K's colour runs, 16k clocks
a step with all of them awake, wait six busy images where they waited three. A strike's event goes to the
table's own hook alone (it is silent and says nothing on either table).

**The key's way** needed nothing: the map is read at the frame's top and the steps are next, so a
key down by then moves the flipper in that frame's image, two refreshes on.

### 99.3 Now

Before is the same tree without this section's change; late frames, and the game's clock against
time over a flip (mean, worst). The ranges are two runs or three:

| | late, before / now | clock, before / now |
|---|---|---|
| 640K, VGA on 86Box | 14-16 / 0-3 of 144 | 0.95, 0.90 / 1.00, 1.00 |
| 640K, VGA on MartyPC | 15-16 / 1 | 0.95, 0.90 / 1.00, 1.00 |
| ...every card fitted (86Box now: 2) | 19 / 0-3 | 0.94, 0.90 / 1.00, 0.95 |
| ...Turbo (86Box now: 7-15) | 27-29 / 7-10 | 0.91, 0.82 / 0.97, 0.76 |
| 640K, CGA | 15-16 / 13 | 0.95, 0.81 / 0.99, 0.93 |
| 640K, Hercules | 15 / **21** | 0.95, 0.81 / 0.97, **0.78** |
| Event Horizon, VGA on 86Box | 2-3 / 0 of 108 | 0.99, 0.95 / 1.00, 1.00 |
| ...VGA on MartyPC | 1 / 0 | 1.00, 0.95 / 1.00, 1.00 |
| ...CGA | 1 / 1-4 | 0.99, 0.94 / 1.00, 1.00 |
| ...Hercules | 1-2 / 2-4 | 0.99, 0.90 / 0.98, 0.92 |

**What is not better.** 640K on the Hercules has more late frames than it had, and Turbo's worst flip
is slower: a ball lying on the middle flipper is struck for so long that eight steps are still
owed when the nine frames are over. Turbo does not go out there.

1,200 images of 640K played by `kchecks.py`'s hand: 4 late on the VGA, 2 on the CGA, 5 on the
Hercules, no wrong pixel. In one other run on the Hercules ONE pixel of one image was wrong, (240, 125) in
image 1002, and it has not come back; its cause is not known.

**Left: the ring cards.** What is dear there is not the strike but the rows as the view goes after the
ball: 8k to 44k clocks of a late image on the CGA, 39k to 85k on the Hercules, and the sprites' spans,
15k to 31k and 14k to 49k. At every refresh the VGA's 144 images had 100 late and have 95, the clock 0.66
and 0.68: an image still has its two steps, and there is no time to pay a debt in.

**`fffeel.py`'s limits** are between the two columns, so what was there before fails every row but Event
Horizon's on the Hercules, which was as good. With `FFE_OWMAX` 0 (no step waits, none is made up
for) both tables' VGA rows fail, on MartyPC and on 86Box.

A Shift tapped for less than a frame could be lost: section 100.

The engine is 320 bytes bigger. The test engine's batch is 48 steps for 64: with its log it is
near a part's 65,024 bytes.

## 100. A Shift tapped is a flip, however short (2026-12-24)

A typed key's press is in the BIOS's buffer whenever it came (22); a Shift types nothing, and the
sampler (27) was blind while an image worked - all of a strike's image. Measured with the ball on the
flipper, 640K on the VGA: 39 of 160 taps of 5 to 25 ms lost, of up to 17 ms. The owner flips with Shift.

**The game has int 09h while it runs** (SPEC.md 53.1.1 lets a bracket). `ff_key9`: the kernel's and the BIOS's
handlers first, then the BIOS's two Shift bits at 40:17; one that has just gone down is a press in `[ff_klat]`,
which the next frame's map gets as it got the sampler's. No port is read, so nothing is taken from the
8042, and a kernel that is told of keys by int 15h (SPEC.md 9.7.2) is as it was. `ff_hook9` takes the vector
behind the load, `ff_unhook9` gives it back on every way out behind it.

**Protected mode keeps the sampler**: the processor does not look at the vectors there. Its code and
its data being two selectors is how the game knows (`CS` is not `DS`). In real mode `[FFL_KCB]` is 0 and the
engine's looks cost nothing.

`tests/flipper/fftap.py`: 40 taps of each Shift, going down at 40 places spread over a frame, then the same with "The
arrows flip": 0 of 160 lost on either table on the VGA, the CGA and the Hercules, and on 86Box's VGA
(640K); 10 holds of each are let go in the first frame that begins after the key came up, as before; the
vector is what it was after leaving.

## 101. The ball at every refresh by itself, and the view by lines there (2026-12-23)

The owner: "On 286+, or when the speed test shows us we could afford it on an 8088/8086, turn on
'ball every refresh' - so the default setting for that should be auto", and "if the machine can
afford it ... can we do cga/herc smooth scrolling on fast frames as well as slow moving ones?"

### 101.1 The machines, measured

`tests/flipper/ffrate.py`, a bench and no row: MartyPC, and 86Box machines it makes in a
directory of its own (any CPU, clock and card). The bar is the flip's (99): the ball laid on a
flipper, its key put down, six frames of two refreshes each, a frame late when it is over by half
a refresh; eight places along each flipper. **640K in its dearest dress**: every card fitted, Turbo
on. Then the replayed games (50), 756 frames. The fine scroll on; the sound as a machine
with no card has it.

**86Box against MartyPC** at 4.77 MHz, before the merge with 99: at every refresh 68 of 144 late in Event
Horizon's flips on the CGA against 73, and on the OTI-037C 75 against 75 and 186 of 192 against 189. The
window's test runs 8% quicker there (4,469 counts, 4,866): 86Box charges less for code full of
memory. What is near a line is told with that in mind.

Frames late at every refresh in the flips, Event Horizon (of 144; 102 on the Hercules) / 640K in its dearest
dress (of 192 on the VGA, 150 on the CGA, 156 on the Hercules), on the engine as it is now. The VGA is an
OTI-037C, the owner's:

| | CGA | Hercules | VGA | what it does by itself: CGA and Hercules; VGA |
|---|---|---|---|---|
| 8088, 4.77 MHz | 67 / 103 | 39 / 93 | 68 / 175 | half; half |
| V20, 4.77 | *26 / 52* | *20 / 60* | *56 / 172* | half; half |
| 8088, 7.16 | 0 / 7 | 0 / 4 | 10 / 68 | half; half |
| V20, 7.16 | 0 / 1 | 0 / 0 | 4 / 22 | **every**; half |
| 8088, 8 | 0 / 1 | 0 / 0 | 0 / 31 | **every**; half |
| 8086, 8 | 0 / 0 | 0 / 0 | 0 / 6 | **every**; half |
| V20, 8 | | | 1 / 2 | **every**; half, by a hair |
| 8088, 10 | | | 0 / 2 | **every; every** |
| V20, 10; V30, 8 | | | 0 / 0; 0 / 0 | **every; every** |
| 286, 6 | 0 / 0 | 0 / 0 | 0 / 0 | **every; every** |
| 286, 12.5 (ET4000) | | | 0 / 0 | **every** |

In italics: before the merges. An empty place is a machine faster than one that holds. The replays say the same
and later: 0 or 1 late of 756 wherever the flips have none. ESCAPEMENT's replay, at the machines by the
line (10 MHz on the VGA, 8 MHz on the other two): 0 of 756. A Sound Blaster 2.0 costs a frame or two: the 8 MHz 8088 with a CGA
1 of 144 and 3 of 150 with it, the 10 MHz one with the VGA 0 and 2.

**So "basically anything faster can" is right of a 286, and with a CGA or a Hercules of an 8088 from
8 MHz and a V20 from 7.16. It is not right of a 7.16 MHz 8088, by a little, nor of an 8088, 8086 or V20
under about 10 MHz with a VGA**: there a refresh is a sixth shorter than the CGA's and the ball's box goes
over the slot byte by byte. A V20 is worth an eighth, not the third its multiplies promise.
Event Horizon alone holds on every one of these but at 7.16 MHz with the VGA.

**The bar taken**: at most one frame in fifty of a flip, on either table. An 8 MHz 8088 with a CGA has
1 or 2 of 150 by the build, a 10 MHz one with the VGA 2 or 3 of 192, each in the dearest dress alone; the next
machines down have 3% to 5%, but for the 8 MHz V20 with the VGA, which had 2 to 7 of 192 over five builds and is left
at half. At half refresh every machine faster than 4.77 MHz has none.

### 101.2 The test

`ffw_speed`, in the window's part (`ffshell.asm`), so that nothing of it is in memory in a game: sixteen
rounds of a signed multiply, bytes put together, a jump and a call, timed on the PIT (`os88pit.inc`), the
least of eight runs. A run is 4 ms on a 4.77 MHz 8088, all of it 35. It is run once a loading of that part,
when the options are opened or Play is pressed. ONE multiply a round: the old test was mostly
multiplies, and called a V20 at 8 MHz as quick as an 8088 at 10, which the game does not find.

| counts, on 86Box (on a real machine some 8% more) | 4.77 MHz | 7.16 | 8 | 10 |
|---|---|---|---|---|
| 8088 | 4,469 (MartyPC: 4,866) | 2,944 | 2,594 | 2,062 |
| V20 | 3,941 | 2,557 | 2,278 | 1,806 |
| 8086; V30 | | | 2,462; 1,593 | |

**The line** (`ffw_fastn`, one a card): 2,900 on the CGA and the Hercules, 2,260 on the VGA. **A 286 and
up is not timed**: yes. The card itself is not timed. The slowest looked at, an IBM VGA's eight-bit
timing, on a 6 MHz 286: none late, in
either table.

### 101.3 The setting

`FFY_SET` keeps the player's word: `FFS_RATE2` yes, `FFYO_HALF` no, neither: the machine's. An older
file reads as it did: the tick was a yes, and no tick was "by the speed test".

- **The box shows what will happen on this machine**, whoever chose it (`ffw_ball`).
- A click is the player's yes or no; **a click back to what the machine would choose is the machine's
  again**, and nothing is kept. So a disk carried to another machine keeps a choice that
  meant something, and no other.
- Another control's click leaves the kept word as it is, a yes on a machine that would say yes too.
- Play: the window answers with the rate (`FFSB_RATE`), and the engine is told it in `FFL_SET` as ever.
- Keys 1 and 2 in a game are as they were, and are not kept.

A greyed Fine scroll box (a VGA) no longer takes the setting off the record.

### 101.4 The view by lines

At every refresh the view moved every refresh already, but in whole rows: its slowest speeds were
2 lines a refresh on the CGA and 4 on the Hercules, twice what they are at half refresh, and attract's
pan moved a row in one refresh and stood in the next. With the fine scroll on, `FFP_CAM3`:

| lines a refresh | the four speeds | top, up and down | a place is brought to |
|---|---|---|---|
| CGA, fine off / on | 2, 2, 4, 8 / **1, 2, 4, 8** | 8, 12 / the same | 2 / **1** |
| Hercules | 4, 4, 8, 16 / **2, 4, 8, 14** | 16 / **14** | 4 / **2** |

The rule (49, `sim/CAMERA.md`) is as it was; `FFPC_ROW` is what its steps 3 and 9 round to. The start address
and R5 land together in `FFV_FLIP`, as ever, and the modules take any line (65). The ball in view:
120,000 images of the model's autoplay, never out of it on the CGA; on the Hercules 21 images, one ball let go by
the finale (94), where the rows' speeds have 18.

- A view between two rows is this setting's alone: a key that ends it (1, S) puts the view on its row.
- Attract's pan is half a row in each of a frame's two images, the same speed.
- With the fine scroll off, and on the VGA in play, nothing is other than it was.

### 101.5 Half refresh with time to spare

The Hercules's chase, 28 lines, was not halved (67.2): a 4.77 MHz machine has not the time. A machine whose
test is 3,500 counts or fewer and which plays at half refresh all the same is told (`FFYO_QUICK`), and there every
step may be halved; the clock still says when (`ffe_half`). A 7.16 MHz 8088 with a Hercules: 0 of 156 and 0 of
756 late with it. **Since the ring's rows are written ahead (90) even 4.77 MHz halves 100 of 120 steps
with it, for 53 without**, and no frame of Event Horizon late for it; 640K's flips have 20 of 156 late for 15,
so its play is left as it was. For the owner, if the look is wanted there.

### 101.6 The normals at every refresh

The faces' normals (37) are made in the wait that samples the Shifts (92.3), which is half refresh's alone.
**At every refresh on a VGA they were never made**, and every strike of the game paid the long way. `ffe_nwait` makes
them now in what an image has left before its present, at every refresh, on any card.

### 101.7 The checks, and what it takes

- `ffauto.py` (`flipper-auto-rate-*`): the window's test, the box for a count at the line and one past it, a
  286, the record's three words with the machine's two and what a click and a click back make of each,
  the file, and the rate and half-steps of the game that begins.
- `ffe12.py --every` (`flipper-every-refresh-*`; 640K: `ffk2.py --halves-every`): every finished frame at
  every refresh against the table, and every image's line against `ffcam.py`. Broken on purpose: R5 left
  alone, 485 of 496 images wrong on the CGA and 379 on the Hercules; the slowest speed a row again, seen by the steps.
- `ffe12.py --quick` (`flipper-chase-halved-herc`).

| bytes | the tip | with this |
|---|---|---|
| the engine | 58,272 | 58,256 |
| the window's part (not here in a Hercules game) | 29,242 | 29,568 |
| the spine, held in play | 16,722 | 16,726, and 2 of its settings |
| `FLIPPER.O88` on the disk | 78,010 | 78,314 |
| the 360KB disks, clusters of 354 | 319, 317 | the same |

An image at half refresh pays nothing for any of it; at every refresh two compares, a third where a view moves.

**The test engine reads its host's word once a frame.** `[ffe_tgo]` was compared three times, and a 3 a check
wrote between the second and the third was taken for a batch: 64 steps logged over the end of the log and what lies
behind it, a CPU in the vectors. The bench met it twice in some 110 runs; every check that replays a script could. The
shipped engine has none of that code.

**Not run**: any real machine; an EGA (it has no fine scroll and the CGA's line); kern_mega, where a 286 is not
timed and the rest is data.

## 102. The disk: a table's file made smaller (2026-12-23)

The 360KB floppies stood at 350 and 351 clusters of 354 (102.5 has them now). The bytes in memory at the first frame
are what they were on every card; only how the file holds them has changed. `FF_ABI` is 16: a
package from before does not list a file of this shape, nor this one a file from before.

### 102.1 The head is packed with the code

The header and the directory alone stand as they are. **The head's small chunks and the table's
code are one LZ4 stream**, `FFC_CODE`, straight behind the directory: unpacked it is the code
(`FFD_A` bytes, even), then every inline chunk as the head has it. An inline entry's offset and
`FFT_HEADLEN` still speak of the head as it is IN MEMORY - header, directory, chunks - so nothing
that reads a head there has changed: `ff_table` puts the chunks behind the directory and
`ffl_v_head` packs what this card reads as before. `FFT_SUM` covers the header and the directory;
the chunks are covered by the stream's own sum.

### 102.2 Groups touch

A group (93.2) was known by the gap before it: a kilobyte or so each, and up to six clusters more to
begin some on a cylinder. **`FFDF_GROUP` in a directory entry says a group begins there**, and nothing
lies between two groups. A group begins inside a cluster, so that cluster is read twice when one card
reads both. The help pages and the window's pictures lie between the cards' runs, where they put the
most groups on a cylinder's beginning (`tools/fftable.py laid` tries every order); each may begin
inside a cluster too, and `ff_rdchunk` and `ff_shpic` step over what lies before it.

### 102.3 Turned chunks

A picture, a pose or a ball's frames pack an eighth to a third smaller by COLUMNS than by rows. A chunk
whose `FFD_FLAGS` has bits 3 to 7 begins with a LIST, of as many bytes as those bits are worth
(`flags & 0F8h`; `FFD_ULEN` is without it), four bytes a record: byte W, byte N, word H. N boxes, each W
bytes by H rows, stand there a column after a column; W = 0 is H bytes as they are, and a record of
zeros is nothing. `ffl_turn` puts them back: the chunk is unpacked at the staging buffer's front and
written from there to where it lives, 21 clocks a byte, 12 for what is not turned. It writes no byte
past `FFD_ULEN`.

The ring cards' pictures are always turned (80 bytes by a band's lines, the cover behind them as it
is). **The rest only where it is worth its time**: `tools/fftable.py grouped` weighs what a turned
chunk costs a launch (`turn_secs`) against the bytes and the reading it saves, at 20KB for a second
(the owner, 2026-12-23), with every order of the file. As it falls now:

| | turned | not worth it |
|---|---|---|
| every table | the ring cards' pictures; the VGA's roll frames, ONE box of 168 x 128: a pixel's place after another and not a frame after another | the CGA's raw ball frames |
| Event Horizon | the CGA's poses | the Hercules's ball and poses: with them its own chunks are one read more |
| 640K | the Hercules's ball and its flippers (behind the regions grid) | both cards' poses |
| ESCAPEMENT | the Hercules's ball and poses | the CGA's poses |

What packs worse by columns, and is not offered: the VGA's bands and poses, the collision maps, the
ball's shapes and the flippers' lists.

### 102.4 Where a group is read

**On a CGA and a Hercules the staging buffer is the FIRST MAP'S claim**, not the picture's: the map
is the last chunk read and is unpacked in its place, and what is turned needs a place it does not live
in. So each of the two reads its own chunks first, and then what every card reads, which ends in the
map. The raw ball frames wait where the picture will be, the Hercules's where its second band will. No claim more, and none bigger but the first map's by a kilobyte. The VGA has its own buffer still, and reads its balls after what every card reads.

**A launch that finds its memory in pieces begins again, once** (`ff_launch`). `ff_memory` counts what
is free, not how it lies: on a 640KB Hercules machine with both tables on a disk, Event Horizon after
640K was refused with "Needs 358K of free memory: has 403K", its last claim of 62.5KB having no hole over
54. Everything is given back, the window's part and the video module with it, and the load runs once
more, 9 s longer. That launch does not come to it: the picture's claim keeps the kilobyte of slack it had, which
keeps it out of the hole the last claim wants. `flipper-turns-herc` is the row; with the slack
taken out it takes 22.9 s for 13.1.

### 102.5 Measured

Guest seconds, MartyPC, a 360KB floppy, Enter to the first frame, by `tests/flipper/ffload.py`; one run
each (two of one build differ by up to 0.2, and by the place of the file's runs on the disk's cylinders, which moves
with every byte of its code, up to 0.5), the VGA's unpacking and turning floors. "Ready" is 24 s after the window came up.

| before (842937af5) / now | at once | ready | int 13h calls, ready |
|---|---|---|---|
| Event Horizon, VGA | 21.8 / 20.9 | 16.0 / 15.9 | 21 / 21 |
| CGA | 14.7 / 14.3 | 9.2 / 9.1 | 13 / 13 |
| Hercules | 17.4 / 16.8 | 11.6 / 11.3 | 16 / 15 |
| 640K, VGA | 22.9 / 22.9 | 16.9 / 17.3 | 22 / 23 |
| CGA | 13.6 / 12.7 | 7.7 / 7.7 | 11 / 11 |
| Hercules | 15.9 / 15.5 | 9.5 / 9.5 | 13 / 11 |
| ESCAPEMENT, VGA | 20.4 / 20.4 | 15.7 / 16.1 | 20 / 22 |
| CGA | 11.7 / 9.4 | 6.7 / 5.7 | 10 / 8 |
| Hercules | 13.9 / 12.3 | 8.8 / 7.8 | 14 / 9 |

| clusters of 354 on the 360KB disk | Event Horizon | 640K | ESCAPEMENT |
|---|---|---|---|
| before this section | 350 | 351 | |
| the head packed with the code (102.1) | 341 | 343 | |
| groups touch (102.2) | 332 | 332 | |
| turned chunks (102.3) | 317 | 315 | |
| 842937af5 without this section / with it | 351 / **319** | 352 / **317** | 346 / **309** |

ESCAPEMENT's file goes through all of it with nothing said in `tools/ffesc.py`. A table whose `flip_store` has more in it than
its sprites' boxes says which boxes they are (`pose_boxes`, as 640K does); wrong ones only pack worse. The
game wants one cluster free, for `FLIPPER.CFG`.

`ffl_turn` alone: a CGA's picture 0.27 s, a Hercules's 0.44, 640K's two VGA balls 0.41.

**Every byte a launch loads is what it was**: `ffload.py --save` on the build before and `--against` on this
one, three tables on three cards, 206,626 to 487,358 bytes each - the head's chunks, the code as linked, the maps, the sound,
the clips, the balls as shifted, the poses, the picture, the VGA's four planes. They are compared at
`ff_main.start`: from `FFE_INIT` on attract runs by the clock, and one build differs from itself.

**A read that does not follow the last MOVES the cursor** (SPEC.md 18.4.8.2) where it was zeroed: the
kernel then looked the file up by its name again, the root directory's first sector, 0.3 s a time.

*(Since section 117 the chunks are not LZ4: the disks stand at 252, 250 and 317, and the seconds are 117.5's.)*

### 102.6 Offered, and not built

| | off each file | costs |
|---|---|---|
| `FFC_TRIG`'s sines are one quarter's mirrored: 257 of the 1,024 stored | 1.5KB | 45 bytes of the spine, some 10 ms |
| the window's VGA picture by columns | 1.1KB | the shell's buffer has no room to turn it in |
| `FFC_PATH`, the scripted path | 0.3KB | `ffe1.py` uses it, and no key of the game's |
| 640K's 12,000 bytes of regions are there twice (the VGA's, the CGA's) | 0.7KB | one copy for all is unpacked by the Hercules for nothing, 0.13 s |
| a search four times as deep in `os88lz.py` | 0.6KB | 45 s of every build |
| the package LZB again (93.3) | 7 to 9KB of `FLIPPER.O88` | 1 s of a launch at once: by the owner's measure, not worth it (117 has 5KB of it for nothing) |

### 102.7 The songs nothing asked for (2026-12-24)

`eh1`, `eh2` and `eh4`, the candidates for the table's music that were not chosen, are out of the manifest by the
owner's word: 2,048 bytes of `EVENTHZN.FFT`, 3.7KB of the block its songs ride in. The numbers of the songs that
stay moved down; everything finds a song by its name. Their sources are in
`docs/plans/floppy-flipper/music/unused/`.

## 103. Turbo's flips (2026-12-24)

A strike's step is 16k to 20k clocks and Turbo wants five a frame: 80k and more, where an image that
composes a flipper under the ball (35k) has room for two. Six thousand of a step are the hit's own multiplies
(91), and the rest is spread thin: no part of it was found to take out. So steps are owed, eight
at the most, and what could be done is that nothing else makes those images late:

- **640K's loose things look at the clock** (`ffe_props`, the VGA): a cell made is 15k to 40k clocks, and they
  were drawn in the first image that was not called long. One that is a refresh old when its props come now
  puts them off, 12 images at most (`FFK_LWAITS`).
- **An image is to be ready 2,400 counts before its present**, not 1,400: half of the late ones had missed by less.

Turbo, every card fitted, 86Box, the mean of three runs, before / now: over nine images 7.3 / 5.0 of 144 late,
over eighteen 18 / 9.7 of 288; the clock 0.97 / 0.99 and, over eighteen, 0.99 / 0.99; the worst flip 0.80 to 0.84 / 0.82
to 0.84 over nine and 0.91 / 0.92 over eighteen. MartyPC: 10 / 4 to 8 of 144, 11 / 4 of 288.

ESCAPEMENT, as far as it was built then, owed no step at all in 16 flips on the VGA (four strikes are 45k clocks
there). Whole: 115.5.

**Not reached**: the debt gone within the flip. It is paid 5.6 images from the key in the mean (5.9 before),
and a ball lying on the middle flipper still owes at the ninth. Tried and left out: four or five owed steps an image for
three, and the displays held while steps are owed; neither was better.

## 104. SCREEN SAVER starts dark, and what is touched lights (640K, the VGA; 2026-12-24)

**What was wrong.** The design's picture of it (`k640/kart.py`) had a can, a slot, two chips and the speaker
just touched, to show how that looks. The page put them out by hand as it loaded; `tools/ffk640.py` packed them
as they were. So the three caps' rings and the sling's bolt (one run), the SOUND slot, chips 4 and 12, the cone
and SAVER's own light shone all through, in play and in attract. And the game had nothing that lights when
touched: every lamp showed its state at full, and no run ever lit.

**One source.** `kart.py`'s scene is the table at rest; page and game both read it out of `k640.json`, and the
page's corrections are gone. The scene has the light of the program that runs, SAVER's, blinking, so a lamp's dark
is its dimmest frame.

**The touch** is `kpage.js`'s `touch()` and `dark()` (`ffk640c.inc`: `ffk_lite`, `ffk_wane`, `ffk_dim`; 464 bytes of
640K's code). An event lights what it touched, by a table with the page's names: 13 runs, and the lamps by the thing or
the slot. It goes down 16, 12, 8, 4, 0, a level in 38 steps: 1.1 s.

- A lamp shows no more of itself than that; what tells where to aim (the slot wanted, ANY KEY, the steps,
  the drive, the heat, Turbo, the programs) never under 6 of 16, the page's 0.35; the program that runs, all.
- **A run is awake while it is at half or more**: in this look, "awake" has the VIDEO card's own frames (they
  are in the file already) and "asleep" the scene's. So the module knows nothing of it. Three things are not the
  page's: a run goes out at once, after some 0.8 s, and does not fade; it lights whatever card it wants; and
  the inlane's line does not light with the bus's as the ball comes to it.
- A chip in its socket is as dark as one that is out: its picture says which.
- **In attract** nothing is touched, and the show's lamps are lit or not, as before.

**The CGA and the Hercules** never had it: a CGA's SCREEN SAVER is two registers and a Hercules has no colours;
their lamps show their state in it, as before.

`ffk2.py vga --looks` reads the card's palette: every run and lamp dark at rest, with every card in and none; a cap
struck; dark a second and a half later. No byte more on the disk.

## 105. The Hercules's displays (2026-12-24)

Three rows were red on a Hercules alone (`flipper-displays-herc`, `flipper-k640-displays-herc`,
`flipper-k640-sound-herc`), put down to one cause: images of a chase leave the displays no time.
640K's two were not that.

### 105.1 A message's time runs in every image

640K's sayings stand for so many seconds and then the next that waits has its turn. The clock of it
is the model's steps, but it was read in `ffkw_pageq`, which a ball on the move has only in an image
with time to spare. A page's end was then seen an image or two late, what was over was lost, and the
next began its whole time from there: the queue fell further behind with each. After twelve
sayings the guest was three images behind the page, VIDEO3 was not up yet as the ball took the bus,
where it alone is shown, and what came after it ran 22 images late.

`ffk_sound`, which every frame ends with, now runs the clock when a message is up and the displays
had no look at it. An image that had its look pays two compares, one with no message pays one.

**And a message's first image is not spent.** The page counts from the image after the first that showed it. The
guest took an image off at once where the message came up while another was up, and where it came up behind a clip,
as the clip ended: its time was counted by whether A message was up in the last image, and not that one. So
640K's queue ran an image ahead at each. On the new layout HLT LIT and PROGRAM END, one behind the other, put it
an image ahead when a chip of the PC was struck in PROGRAM END's last: the page drops the PC's words there, the guest showed them for 39
images. Nobody would have missed either, but the page is the owner's. `ffkw_say` and
`ffkw_pageq` now say that what comes up was not up before; and a clip that is asked for and not begun counts as one that shows
(a long image of the VGA has no display's part, and the clip begins in the next). Neither this nor the VGA's clip of that day was 105.1's
doing: the same game without its clock had both.

`ffk2.py --displays` holds the message's clock to the page's in every image, to the step. Before: 1,644 images of
the CGA's game off, and 452 of the Hercules's; now none.

**The image Turbo begins or ends in.** Four of Turbo's five steps are counted, and the clock runs at an image's end or in
the next one's look. It scaled the steps by whether there was Turbo THEN: the four of the image Turbo began in lost
a step or not by the remainder that was kept, so the same game was a step apart from the page in one run and not in another.
`[ffkw_tb]` now has the Turbo the image began with, and the steps are scaled by that. With it out the
VGA's game is a step off in 103 and 104 images of two runs.

The check itself was red with the game right, in every run of the VGA's in one place and one of three of the CGA's. It reads the guest before the image's end, where an
image without a look is not counted yet: it allowed that image's steps, and not the odd step on top. It now
takes off what is still owed and allows nothing. Its stage puts Turbo on between two images, which play never does: it counts
the image that has ended first. And its look at the CGA's glass went by the colours of the last image it had JUDGED, not of
the image before: the one or two wrong of 330 that it had in every run were that, and are none.

### 105.2 A spot on the bus's page

The ball gets on the bus from VIDEO's slot at x 21.7. `ffkw_val`'s `.ballx` took x - 24 as unsigned:
the ball's picture went 104 dots to the right, which is a row down, and its last row, on a row that
nobody clears, stood until the page went. Seen when that first image was the one drawn. It is
reckoned from -8 now, where nothing is negative.

### 105.3 What the check did wrong

`ffk2.py`'s game is put where things begin by writing into both models between two steps. One such
stage took the ball out of the drive in the middle of its clip. The page's `step()` sees a clip end
only as a change within a step, so the page's own noises of the drive ran on for a clip that was
gone, and the guest, silent, was called wrong. Staged on the CGA the same cut fails the same way.
In play a hold cannot be cut. `ffkpage.js` now tells the page. No limit was moved, and three things are held closer:

- the ball is put on the bus at x 22 as its page is drawn, and no spot may stand for more than half a
  second. With the old line both the CGA (97 images) and the Hercules (81) are red;
- the page's time has a hair added: 90 thirtieths of a second added up came to less than three
  seconds, and a page of the reference stood 91 images. The guest's exact 90 was "never the
  page's" for 22 images of the CGA's game and 29 of the VGA's once 105.1 was in; now 0 and 8.

| 640K's game on a Hercules, half refresh | before | now |
|---|---|---|
| images never the page's (runs) | 39, 73, 73, 95 | 0 in seven |
| behind by more than half a second, images | 39 to 139 | 0 |
| late frames of 5,508 | 40, 47, 48, 56 | 48 to 60; 53, 54, 65, 65, 75 with 105.5 and 105.6 |

### 105.4 The ball's two boxes, when they meet (the CGA and the Hercules)

640K's played game had one wrong image of 1,199 in about one run in four: two of the ball's pixels
gone. `FFV_BALLC` makes one box of the ball's old place and its new one when they meet, unless the
box round both is no buffer's: 12 bytes by 24 rows. Then it makes two and wrote the upper one first,
as it does for two that are apart. A blur frame that has gone six addresses left from an odd one
shares a word with its old place and the union is 14 bytes. The old place's box, written second, put
the table back over what the ball has in that word.

When they meet the old one is written first, whichever is the upper; the test for a box near the
view's top looks at the higher of the two, and `ffv_hwin` (67.3) takes the first line and the last
of both. 16 bytes a module. `ffocc.py --check` (`flipper-cover-cga`,
`-herc`) gives every blur frame such a step: with the old order 26 of 27 images are wrong on the CGA
and 33 of 35 on the Hercules, with the new none.

### 105.5 A chase has the time (the Hercules)

`flipper-displays-herc` was red after the pause: ten images with line A of the upper display wrong as
the view came to it, eight to nine further before all was written. Every part of every image of
that game was timed (1,847 images; the base of this work, one run). An image in which the view moves two
rows or more (456 of them) has **73k clocks** left before its sync in the median, less the late pass's
margin, and 58k at the lower quarter. Section 55's chase had none: section 90 has made the rows cheap
since. What was left went to rows ahead (90.1), 16k to 59k clocks an image, while the line stood.

Two causes, and both are rules that had outlived their reason or never had one:

- **`FFV_DLATE` wrote nothing of the display shown when the view moved two rows or more**, whatever the
  time. It does now, on the Hercules, WHEN ROWS HAVE WAITED A THIRD OF A SECOND (`FV_DCAGE`, 9 images): one
  line, or the score, an image, when what is left covers it and 12k clocks more (`FV_DCRES`). The price
  of a line is the module's, 292 clocks a unit (`ffv_dbud`), which has the glass's part in it: 35k for a full line
  of words, about 15k of it in the picture and 11k on the glass, in the next image. Nothing is forced.
- **The display out of view was written a dot row at a time.** The words changed as the view set off, one
  row of line A was written, and three images later that line came into view half made. What the check
  called wrong was the mixture: the old line, whole, is let stand a second. Now a line there is begun
  only when all of it fits (`fd_write2` with `FD_WHOLE2`), at half the price, as none of it goes to
  a glass. Section 48's rule now holds for a line that comes into view.

A look at rows of which nothing fits was 5k clocks a display and was taken in every such image. What
the least of them needs is kept, and with less than that and no new row there is no look.

**Why not at once.** The first build wrote as much as fitted in any such image. A replay said it cost nothing (0 late
of 768; 7 and 7 of the camera's 6,144 images, 8 and 12 before), but in a game played with keys at half refresh 3 to 5 late
images of 360 followed such a line, and 1 before: what was paid on the glass, 30k to 75k clocks where two lines
had gone, fell on an image with a flipper's step or seven rows of its own. One line and the reserve left 3.5;
the wait leaves 1.5, few images being a chase that old. The whole played game, side by side on one tip, 24 runs each: **15.4 late
of 360 without the mends (sd 5.0), 16.6 with them (5.2)**: within the spread. On the build that was merged after it
14.4 (10 runs, sd 4.2), and 19.4 (4.8) beside it with a page not kept back at all (`FV_DHOLD` 0), so that is not what costs. Runs of one build differ by more: 7 to 26.

**The CGA has the second mend and not the first**: its row held, but in one run of four of `--half` below a line of its
upper display came into view half made too, 5 images. With `FD_WHOLE2` none in three. Its late frames of 768 at half refresh are
Event Horizon's 1, 0, 0 (one late image in fifteen runs without it) and 640K's 3, 4, 4, 4, 5 (4, 4, 5 without it on the same table).

**The check**: `ffe9.py --half` (`flipper-lines-arrive-*`). A game paused as the ball goes up the lane, and
resumed, twenty times, with time for the displays in one image of the way alone, more or less of it.
Whatever a line in view says, it must be the line of one canvas the model has held. Without the second mend
2 or 3 images are mixtures, in each of three runs; with it none.

### 105.6 What is owed is paid top down (the CGA and the Hercules)

`flipper-played-herc` was red in nine runs of sixteen, eight of them at EVERY refresh alone, in images that ran late.
(The ninth, at half refresh, which a 4.77 MHz machine plays by itself (101), was 3 pixels and may have been 105.4's.) After the sync the
sprites went first, in the beam's order (90.6), then the display's rows, and the ball after both unless
ALL of it began below the ball (52). In the image that was timed a display above two flippers was paid
40k clocks after the sync, and the beam had passed it.

`ffv_posew` now takes everything in one order. The display's rows go before the first sprite that begins
below them. The ball's boxes go as soon as all that is left begins below them, which is section 52's
rule asked where it can first be true and not at the start alone. It costs a compare a sprite (`[ffv_nxt]`).

Red since, at every refresh: 4 runs of 32 (three builds), and one of the four was 105.7's. The other three have
a flipper at the view's top, 8 to 24 lines down, or a lamp, in an image of three or four refreshes, which is paid first
as it is and still behind the beam. At half refresh none of 32 had a wrong image. The CGA: none of 8 at either rate.

**The VGA pays as 52 had it**: its sprites, and the ball before them only if it is wholly above them all
(`ffvga.asm`, `FFV_BALLW`). Its display's rows go down before the sync and are not in it. Not changed.

### 105.7 A row that is owed as the view leaves it (the CGA and the Hercules)

Met once in the runs for this section: 24 images running with 16 pixels of the score's top line old, as the
lower display came into view at every refresh. The ring holds rows beside the view (90.1), those the view has left among
them. A sprite that is owed to the glass is paid in one view alone, so its rows that the view leaves are not held
(`ffv_leave`). A display's rows were always paid in the image that wrote them and needed no such care, until a page
was kept back (115.6): a row could leave the view unpaid, count as held, and be back in view as it was, for
as long as it stood there. `ffv_leave` now asks for the display's rows too; one call.

`ffe9.py --half` stages it (the view a row up and back while a page is kept back): 24 of 32 looks
wrong on the Hercules and 16 on the CGA before, on this section's build and, on the Hercules, on the tip without it; none now.

### 105.8 A display's rows under the bug (640K, the VGA)

`flipper-k640-displays-vga`, three looks at PROGRAM END: two dots of the program's bar at the right end of row 22 with the
layer dark there, for as long as the page stood. The display had written them dark. The bug walks by that corner, its
cell over it, and on the VGA the ground under a loose thing is KEPT and put back as it goes (81): what was put back was the
corner as it had been. Only a third of the way from place 9 to 10 is by a display, and only a VIDEO card of two levels
has it stop there.

When a loose thing's cell has gone on the glass (`ffv_pone`), the rows and bytes of a display that it lies over are owed
again, but for what the thing itself is over: those are asked for when it leaves (`ffv_lstale`, `ffloose.inc`). So
nothing is written over the thing, and beside it no old ground stays. For a thing by no display it is a few compares. The CGA
and the Hercules make the ground from the picture and never had this.

`ffk2.py vga --corner` (`flipper-k640-corner-vga`) puts the bug at all 39 places, turns a display's rows over under it and sends it
on: 16 pixels stay wrong without this, none with it.

## 106. 640K's drive: a disk read with the door shut (2026-12-24)

**What was wrong.** A pose is its box's whole rectangle. The disk's box went to x 44 and the door has 37 to 42, which
was right while a disk only came through an open door; since the loading tray it comes in from above with the door
shut. So the disk's picture took 25 lines out of the door while it was read, on every card. On the CGA and
the Hercules a box that goes puts back what it lay over (`FFJ_PAIR`); the VGA does not, and there the hole stayed until
the view had gone from it and come back.

**The disk's picture ends where the door's begins** (`k640/kprops.py disk()`, x 36). The two boxes meet no more, and
`kprops.py` holds every pair of boxes to that (`MEET` is empty): the VGA has no way to put back a box that another one lay over.
No code changed. A disk that comes through the open door is cut at the door's line, 8 pixels sooner,
for 0.09 s on the way in and out; where it lies it is whole. The page draws the same pictures. 768 bytes less on the VGA.

`ffk2.py --door` (`flipper-k640-door-*`): the model's own read with the door shut and with it open, every image of it and of four
seconds after, the view still, then gone from the drive and back; and the shut door whole in each. Before: 201 of 299 wrong on
the VGA, and a hole during the read in 50 to 67 images on the three cards. The played games had it by luck of the hand.

`ffk2.py --chips` ran into an IndexError: it wrote the hold's time behind `[ffs_state]`, where a flipper's angle is now. It is
mended, and a row (`flipper-k640-chips-*`): no other sees all 24 out and back.

## 107. A line in the middle, and the frame of a page (2026-12-24)

The owner: "some of the text/lines/etc in displays are not centered", and "the fix should be generic if
possible". Lines were put in the middle by whole cells, of 6 dots for the score and of 4 for words, a line with a
figure for five digits whatever it had, and rows 0 to 20 of the 24 were used.

### 107.1 The rule, for every table

**A line that is in the middle has as many dots free on its left as on its right, or one more or less, by its own
width with the figures it has now.** n letters are 6n - 1 dots in the 5 x 7 and 4n - 1 in the 3 x 5. That is odd and the
display is even, so there are always two places as near: it takes the one that begins on an even dot, which is what a
byte of four dots can be shifted to cheaply. `tools/ffdmd.py middle()` is the rule, and everything else is held to it.

**A table computes no column.** It says what the line is, and this is done for it:

| | who puts it there |
|---|---|
| the engine's lines (29): score, objectives, messages, attract's pages, the count, the letters | the video module, `ffdmd.inc fd_bigc` and `fd_smalld`: the blanks round a line are taken off, and what is left goes in the middle. A line in the table file begins at its first letter (`fftable.py text_line`), so a number has all the room there is |
| a page of a table's own (86) | `align: "center"` in the page; `ffpages.py` places what never changes, `ffpages.inc` what has a figure |
| the browser page | `FlipKit.middle` |

`_` in one of the engine's lines is a blank that keeps its place: the letter that blinks, a space given in a name.

**The frame** of a page with a score, on every table (`FFW_Y*` in `ffabi.inc`, `Y_*` in `ffdmd.py`, `FlipKit.FRAME`):

| rows | |
|---|---|
| 1 to 7 | the score, or the letters. In small letters (the three best) rows 2 to 6 |
| 9 | the rule, dots 2 to 61 |
| 11 to 15, 17 to 21 | two lines of words |
| 23 | a clock or a bar, one row, from dot 2 |

A page composed otherwise has its own rows. It takes the rule sideways and nothing else.

### 107.2 How it is drawn

- **Small, an even number of letters:** a letter is a canvas byte, as before. **An odd number stands half a cell on:** a
  byte is the last dot of one letter and the first two of the next, made of both and stored whole. It is drawn
  when either has changed. When a line goes from even to odd or back, the cells it lay in are drawn too.
- **Big:** pairs of letters are three bytes, from byte 0 for an odd number and from byte 2 for an even one, and come
  out in the middle by whole letters. Nothing is shifted. When a score gains a figure and the pairs move, all of them are drawn:
  a few times in a game. **Ten characters, a score from 10,000,000 up, stand a dot and a half to the right**: their pairs
  would begin half a byte in.
- What a line last was says how it lay, so no state was added.
- `fd_write`'s groups (48) are the frame's rows.
- In `ffpages.inc` the runner could draw at any even dot already; it was told to stop at every fourth.

A line, from its turn in `ffe_dline1` to its end, figures and all (MartyPC, CGA; clocks):

| | before | now |
|---|---|---|
| the score, one pair of its letters another | 10,200 | 11,200 |
| the score, a figure longer | 10,700 to 14,900 | 18,500 to 19,100 |
| 16 small letters, all of them others | 13,100 to 13,600 | 12,600 to 12,800 |
| 13 and 15 of them: an odd number | 11,700 to 13,100 | 15,000 to 16,300 |

So a line of words asks 4,000 counts of the image (`FFE_DWORDC`), the score 3,200 as before, and a score of another length 1,600 more
(`FFE_DWIDEC`): with less it waits, the words go before it, and `ffe_dlate` ends its look when nothing fits. With 3,200 for all of them attract's
page on the CGA missed a retrace as it turned.

An odd line in the runner is dearer than an even one too (a word a row, over what is there), and `ffg_cost` asks half as much again
for it.

**What it takes:** 384 bytes in each video module, 80 in the engine, 10 in 640K's code; `FLIPPER.O88` is 1,088 bytes longer, a cluster of a
360KB disk; the table files are no longer.

### 107.3 What moved, and what did not

- **Event Horizon:** every line. The skill shot's three lanes are seven rows high and were eight: the words stand on row 15 now,
  and a dark row is wanted between. A tilt's message has a second line, BALL IS LOST, which the objective after it has;
  TILT stood alone over an empty half. The seven clips are as they were: their words are in the middle, or beside a picture.
- **640K:** the pages with a score have the frame, a card's page too. Kept: a program's load page, the bus, the memory, the processor,
  the bug, PARITY CHECK and the best score. `EXTRA BALL`'s ball and +1 went four dots right: they were 16 and 23 from the sides.
- **ESCAPEMENT:** the pages with a score have the frame; the page that stands in play (`stand`), which has no rule, moved a row down whole. A picture with
  words beside it that stood plainly to the left went over as a whole by canvas bytes (`eclips.py balance()`: 17 pages, up to 21 dots free on
  the right and none on the left). The pages of the music box, seen cut at row 11 while a song is chosen (115), were centred sideways
  alone, and `eclips.py` refuses one whose first two lines go lower.

### 107.4 The checks

`tests/flipper/ffmid.py` (`flipper-middle`, on the host): the rule, the engine's rows, and every page of every table. On the guest the rows
that hold the displays to a drawing hold them to this one (`ffdmd.py page()`): displays, states, attract, scores, 640K's and ESCAPEMENT's;
`webcheck.js` holds the browser page's to the same.

## 110. A table of another height

ESCAPEMENT (`plans/floppy-flipper/esc/DESIGN.md`) is 640 lines; the others are 600.
**The height is the table's**: `FFT_H` in its head, in world lines, a multiple of 4.
The width, 320, stays everybody's.

| | Event Horizon, 640K | ESCAPEMENT | from |
|---|---|---|---|
| square units | 0 to 719 | 0 to 767 | H x 1.2 |
| the collision map, a level | 160 x 300, 48,000 bytes | 160 x 320, **51,200** | H / 2 rows |
| the regions grid | 80 x 150, 12,000 | 80 x 160, 12,800 | H / 4 rows |
| card lines, VGA and CGA | 600 | 640 | `FFP_TLINES` |
| ...Hercules | 936 | 1,000 | x 1.56 is 998.4: the whole scroll row over it, the last two lines nobody's |
| `FFP_YK` | 1 / 1.2; 1.56 / 1.2 | the same | a line is a line at any height |
| the VGA's compose buffer, line | 600 | 640 | H |
| ...its pose store | 147 lines, from 672 | 107, from 712 | H + 72 |

(DESIGN.md's first count of a map, 160 x 384 cells, took a cell for two square units
high. A cell is two WORLD lines: `ffsim.py`'s row is y x 54,613 >> 25.)

### 110.1 Who is told

- **The physics** (`ffphys.inc`). The number of rows is in five compares of the hot
  path, so it is a constant there still, and `ffp_setup` WRITES IT IN at the launch:
  `FP_ROWS` assembles the compare and notes where its word is. No clock is added, and
  Event Horizon's bytes are the bytes there were. What is not in the hot path reads
  `[ffp_rows]`. The tables by row have room for `FFE_MAXROW`, 320. A place is under
  1,024 square units (`ffp_rowt`), so 852 lines would be the most.
- **The VGA's module** (`ffvga.asm`). The compose buffer's place is a constant in
  eleven instructions: `FFV_AT` does the same for them, `FFV_INIT` writes them. The two
  save areas follow it. The pose store is the file's (`FFJ_STORE`) and always was.
- **The ring cards** (`ff6845.inc`) read `[ffv_tln]` and `[ffv_trw]`, three times an image.
- **The spine** shows the VGA's bands as they land; the last is the one that ends at `FFT_H`.
- **A write to code goes through DS**, before the code runs: what the launch's linker does
  to a table's own (85.1).

### 110.2 The help pages of a tall table

A page is 200 lines at the END of the VGA's memory, lines 619 to 818 (66.3), so on a 640-line
table its first 21 lie over the TABLE's last. They are kept in the claim with the rest and
put back. 116.1 has the rule that comes of it.

### 110.3 The sound's bank

It rides behind the first map (14), where a 51,200-byte map leaves 10,240 of the chunk's
61,440 for it; Event Horizon's bank fits, a table's songs may not.

## 111. The split palette (VGA)

`plans/floppy-flipper/clockwork/tower/towerkit.py` painted the table with **more colours
than a card has**: entries 192 to 255 and art 48 to 63 mean one thing in lines 0 to 199
(the clock, `top`) and another in 424 to 639 (the gears, `low`). A view is 200 lines, so no
view shows both; from line 200 to 224 it shows neither.

**The rule: no image ever shows an end's pixels in the other's colours.**

### 111.1 The block

A second kind of block, told by `FFBK_PAL` = 0FFFFh; 640K's is as it was. It lies at the front of
the VGA's second ball's segment (`FFL_BALL1`): this table has one ball, and its colours are 33KB.
`ffabi.inc FFZB_*` is its layout, `ffvsplit.inc`'s head how it is used.

**Every entry is in a GROUP**, 24 colours at most, written whole in one window: the art's five,
the ball's, eight of lamps, nine runs that turn by the clock, fifteen the table's code says the
frame of. A group's record says whose it is - an end's or both's - and where its colours stand
now. The block has a source and a time for each group in each of the five LOOKS.

### 111.2 The crossing

Eighty colours are more than a blanking window takes (48: section 82), and two windows take
them. `FFV_FLIP` is told every image's line, and decides:

1. **A bank is begun in the window of the first image that shows neither end.** Not before:
   the end being left is on the glass until then. It is written from its first colour
   to its last, ahead of every run: 44 colours in that window, which is a blank's worth, and
   36 in the next. How late in the blank the window is does not count: nobody sees them.
2. **An image that shows an end wants that end's bank whole.** What is left, 44 colours at
   most, goes in the window the image comes with - unless a ball's box at the view's top goes
   before the colours (`FFR_ROW0`): then it is written before the image is shown, while the
   glass shows neither end.
3. **What gives way is the view.** An image that jumps from one end into the other, or turns
   back with the bank half written, has nowhere to write 80 colours unseen. It is
   shown from line 200 or 224, whichever is nearer, for that image; its own line comes with
   the next. The ball is drawn where it is; the view is late by one image.

The camera's top speed here is 24 lines an image and the gap is 25 lines, so a chase always
has an image in the gap and rule 3 is for the cut (49, step 9) and for a view that turns.

`tests/flipper/ffs1.py vga --cross` drives the view over the gap at 1 to 24 lines an image, turns
it back there, jumps it and shakes it between the ends, and judges every colour of every image,
at both ball rates: none of the other end's. A turn or a jump holds the view 1 or 2 images; shaken
from end to end EVERY image it stands for 15. With the rule taken out (`FF_SPLITBREAK=1`) 34 of
its 35 runs are red: the one that is not turns back up before it has left the gap.

**A bank is put together when it is wanted**, from its groups as they stand then: the state's
frames, the lamps, the look. A group that changes joins the queue if it is both ends' or the bank of its
end is in; another end's is only kept. While a bank is still going in, the queue waits - so a view thrown from end to end every image, which
none is, keeps what both ends have waiting too - and what
changed since is written over it, not under. **Only the runs of the end in view turn.**

### 111.3 A look that goes over with the ball at the view's top

A ball's box near the view's top goes before the colours (`FFR_ROW0`), and what is left of that window takes some ten
colours, less than most groups are: the queue stood, and with it all that turns, for as long as the ball was there. Where the
music box throws the ball out under a view that waits for it (114.4) that was the look of the song itself: 23 images till its last colour
was in, none of the art for 16. So **while ten groups or more wait, and until fewer than three do, the colours go first**
(`FFV_ZMANY`, `FFV_ZFEW`, `[ffv_zgo]`; a table with ends only): six images. The ball's box is then behind the beam in the first of an
image's two refreshes, right in the second, as 52 has it for a flipper's. `ffs1.py vga` and `ffsp.py vga --glass 5` were red without.

With fewer than ten waiting the ball's box is first as before. How long a group then waits, in 13,771 images of three
games, 1,616 of them with the ball in the view's top 36 lines: 6 images at most in the two played, 11 (0.31 s) once in the
rows' own. So there is no rule for a single group that waits; a ball that stayed there longer would make them wait longer.

## 112. ESCAPEMENT's file

`tools/ffesc.py`, on `tools/ffk640.py`'s terms (71): `ESCAPE.FFT`, `make flipperdisk`'s
`escap360.img`. Its code is `ffesc.asm` and what that names.
No level 1. Its props are 114's, its words, sound and attract 115's, its help 116's.

- **The VGA's plate** is `out/escapement.json`'s index picture, whole; the flippers' five
  poses are its own, laid under what it says is overhead (`over`) and kept in bands (80).
  The glass of the displays is dark: the preview's words are painted over.
- **The small cards' plates** and their flippers' six poses are `esc/ecards.py`'s and
  `eprops.py`'s. The CGA is green, red and yellow (3D8h 2Ah, 3D9h 10h): the first of five pairs
  in `FFBK_PAL`, told once (`FFV_CSET`).
- **The ball** is `esc/ball/out/`'s, EARTHSHINE; `BALL` in the tool is the one place it is named.
- **The constants and the props come in two parts**: what the engine copies (`FFQ_SIZE`,
  `FFO_SIZE`), and arrays behind it that are read where the chunk lies - the nights, the paths,
  the rail's thirty segments, half a swing of the pendulum.

## 113. ESCAPEMENT's step

`esc/esim.py` is the specification (`esc/MODEL.md` in words), as `ffsim.py` is Event Horizon's:
`ffesc.inc` a routine a method, `ffescr.inc` the rules, `ffescd.inc` a variable a field. What
its step has in line that is 640K's too - the move, the three bands of flippers, the regions'
cell - is `ffstep.inc`, macros both tables' code takes.

- **The latch and the mice.** A fast move asks about the cells of a patch in rows the engine
  marks, two kinds: between two columns (its GATE), and left of one (its BANK). They are used the
  other way about here: the mice's board is the GATE, 81 to 84, and the latch, which has only
  the wall to its left, the BANK. As named, the left half of the table would have gone the long way
  on forty rows. The two never share a row, and the tool refuses a table where they do.
- **A held ball, a riding one and one going back in time** ask the engine for nothing: no cell,
  no region. A riding ball is one place and one speed on a segment.
- **The ring** is 164 places, two words each, one every fourth step. Time goes on from a
  loose place only when nothing solid stands there now: a mouse or the shut latch is one
  place more to go back.
- **The last mouse caught in a tilt** is heard by no rule, so the drain sets `mice_t` to 1:
  they are out with the next ball.
- **`FRIC_N` is 1 here.** The grip (91.1) was an addition for 2 and 3 and a multiply for any other;
  for 1 the same lines are a subtraction, 2x - x: `ffp_setup` writes the one opcode, at each
  launch.

`tests/flipper/ffs2.py` plays `etrace.py`'s scripts through both.

### 113.1 Measured

MartyPC; the VGA's are floors (no ISA wait states). The model's trace: 60,000 steps on the
VGA, 20,000 on each other card, all 75 values and every event the same. The scripts meet 48,
44 and 46 of its 52 events: the rest are not proved on the guest.

Clocks a step (mean / 95th / worst), `ffs2.py --cost` and `ffk2.py --cost`:

| | ESCAPEMENT, VGA | 640K, VGA | ESCAPEMENT, CGA | 640K, CGA |
|---|---|---|---|---|
| free flight | 3,640 / 6,232 / 15,814 | 4,003 / 6,747 / 12,538 | 3,529 / 5,523 / 16,765 | 3,850 / 5,942 / 13,758 |
| a wall met | 9,338 / 15,355 / 20,183 | 9,103 / 14,768 / 16,528 | 9,252 / 14,596 / 16,697 | 8,504 / 12,818 / 13,243 |
| a flipper struck | 14,156 / 18,504 / 18,909 | 15,216 / 18,703 / 21,179 | 14,302 / 16,943 / 16,943 | 14,150 / 16,982 / 18,693 |
| every step | 3,279 / 6,156 / 20,183 | 3,778 / 7,179 / 21,179 | 3,035 / 5,584 / 16,943 | 3,726 / 6,840 / 18,693 |

Late images of 768 in a replayed game (`--frames`; no props, no words and no sound of its own
yet, so these will rise):

| | VGA | CGA | Hercules |
|---|---|---|---|
| the ball at half refresh | 1 | 0 | 0 |
| ...at every refresh | 7 | 13 | 9 |

**A hard flip** (`ffs2.py --swap`): the ball put off a lower flipper as fast as the model lets
one be, into the ramp's mouth, the keys struck as it goes. The view goes from line 440 to 195
in 14 images. It crosses the gap 239, 224, 209, 195: the bank's two windows cost 8.4k and 7.5k
clocks, against 5k to 6k in an image elsewhere, with 48k idle at the least. Of 39 refreshes
judged colour by colour none was wrong, none late, and no view was held.

**The VGA on 86Box** (`OS88_EMU=86box ... --late`: an XT at 4.77 MHz with an OTI-067), the
same game at half refresh: 1 image of 768 late, none of the 27 about the gap; from a present to
the image's work done, 54,213 clocks by the guest's own timer (95th 73,120, worst 141,652).
MartyPC by the same count: 0 late, 53,341 (71,444, 132,356).
86Box is not cycle-accurate: it says that a card with wait states of its own does not change
the answer, not what an image costs.

Memory a launch claimed at its most, before 114, KB, all of it / as `NEEDKB` counts it (93.6): VGA 295 / 216,
CGA 317.5 / 238, Hercules 371.5 / 321.

## 114. What moves and lights on ESCAPEMENT

`ffescv.inc`, once an image; the web page's rules (`web/tables/escapement/table.js` `pose()`,
`lamps()`, `look()`), and the small cards' poses `esc/CARDS.md`'s.

### 114.1 One answer for three cards

- **The timers**: an event starts one (`ffz_event`), the steps left of what it lights - a cup, a
  key, a mouse's leap, a lever and its rodding, her hoot, a job, the vane, the spinner, the spring,
  a wheel, the ring of light when the clock strikes. Not a time compared with now: a word of steps
  comes round every 7.8 minutes.
- **The rounds** go by the steps alone: the blink, the jobs' at midnight, the keys' light going round,
  the mice's noses, her eyes, the watch's hand.
- From these and the model's words, `ffz_frames` makes the frame of each of fifteen things and
  `ffz_lamps` a bit for each of 34 lamps, nine groups of a byte: a job's bulb is two, its lower half lit when the job is
  begun and its upper when it is done, and what the asked one lacks blinks. **The VGA is told both as they are.** A CGA and a Hercules have
  a box for each, told to the wheel (19) when it is to show another picture.

A freeze stops what turns; the lamps go on. A finished game asks for nothing.

### 114.2 The VGA: colours

No thing on it has a pose but the flippers and the plunger (114.8). **The looks**, first that holds: time runs back; the game over (the
workshop); midnight, whatever song is on; Mountain King; Greensleeves; the workshop. While time runs
back what turns turns the other way (`FFPL_BACK`). Midnight's wheels are no faster: the art says so.
What strikes the ball lights it: its flare, once in 0.34 s at most. A change of look goes over in
some seven windows, as 640K's cards do (82).

### 114.3 The small cards: boxes

52 props and lamps behind the four flippers, `ffesca.inc FFZP_*`'s order. The CGA's 38,808 bytes are a claim
of their own; the Hercules's 33,616 are behind the blur frames, and the plunger and `great` are kept with the flippers
behind the regions grid (`FFBK_SEG` = 3: so many less one props there with them). All of them move: nothing had to stand
still for room. A CGA's look is its pair of registers. A long image leaves the boxes to the next.

### 114.4 The view, when no ball is loose

The engine's camera had one rule for it: no ball in play, so the nearest line that puts it in the zone.
**`[ffe_camh]` is a table's own word**, a near pointer FFTH_INIT may fill, asked in every state but `FFST_PLAY`;
a table that says nothing is as it was. `ffz_view`:

| the ball | the view |
|---|---|
| rides, or goes back | follows it as a loose one, at its own speed |
| in the cup | its line |
| in the shaft, lost, the game over | stands on the lower display, its name over it: line 426 |
| carried, or the table stopped | the nearest display to where it will come out, whole, while there is time to be back |
| let go in the lane | stands till the plunger is at rest (114.8), under the launch's clip too |
| in the music box | goes once to its line and stands (`esc/ROUND7.md`, 7.1): the box, its lamps and the lower display's first 12 rows (VGA 264, CGA 272, Hercules 412 of its own lines). The lid's clip and the pages are made for those |
| thrown out of the box, the first 0.8 s | stands till the ball has fallen into the zone, `[ffe_camst]`: the engine asks it in FFST_PLAY |

`ROUND7.md` has the Hercules at 271 as it is, the box in view: that is for a view of 348 lines. The engine's is 312, and
the display whole put it at 456, the box above it; so it has a line of its own like the others.
The time a carried ball has is its legs', read in the table's own chunk (`FFL_KONST`): the engine's
copy of the constants ends before them. A stop that lies over the box counts the box's hold too: without it the view left for the ball at the end of
MIDNIGHT's clip, and came back.

The CGA's and the Hercules's last line is where the lower display is whole at the view's top (434, 672): at the
table's foot a CGA's 192 lines would cut half the score off.

### 114.5 The cover

*(Up to twenty zones since 60.9, none shorter than the ball; the figures there.)*

A loose ball is drawn under the rail, her head and the cuckoo's roof (60). It is 448 rows, and as two zones
36,288 bytes; the VGA's module keeps 13,376 (60.8). **No row was given up.** The cover is thin strips with nothing between
them, so it is kept in eleven zones where they fit (`FFCV_ZONES`), chosen for the fewest bytes: VGA 13,327, CGA
10,957, Hercules 17,071. What no floor ball can reach is left out (`tools/ffesc.py reached()`: 1,800 of the
VGA's 13,400 pixels). A file of one or two zones is byte for byte what it was.

**A box is tested against what a zone holds.** Two zones of one table had one span; eleven do not, and a ball
in a zone's lines but far beside it read the line above's. The picture check found it, as a few pixels of the
ball gone.

### 114.6 The checks

`tests/flipper/ffsp.py`: a game replayed an image at a time. What each thing should show is worked out in
Python from the model's own fields and events, and held to the guest's words in every image; the glass is
judged against those, on the VGA every colour of it, and it says how many images a box in view was behind.
A time may be out by an image's steps, a round by its rounding. `--cover` makes every read a ball's box can make of
the cover's zones, with no machine: without 114.5's test 50,000 of 182,400 are another line's.

Four games, 7,500 images: every word as the model says, through all five looks, midnight, a freeze, the catch and
time running back. Glass: VGA no wrong pixel in the last build's 193; Hercules 0 wrong of 290; CGA, EVERY image of 1,000 judged, 4 with
two to four lines of a box cut by the view's edge in its other pose for one refresh, as rows made ahead come in.
**Broken on purpose** (`--break dest`, `--break hour`): the arms, the signs and the trapdoors; the hand.

### 114.7 What it costs, and what gave way

As first built the walk was 20k clocks an image, 9k of it the state and 11k the boxes, and at every refresh it
was made twice a frame. Nothing was cut; four things changed:

- **It is made every second frame**, and at once when an event has lit something. In between the VGA's module
  is told that nothing is new (`FFPL_SAME`) and turns its runs.
- **An image that is long, has a flipper to draw or moves the view three lines (five, before 115) leaves it to the next**, six (four) running at
  most (the small cards; on the VGA a long one alone).
- **A box more than 48 lines from the view stands as it is**, whole, and is told when the view comes near: two wheels at the
  foot were ten changes a second to a picture nobody saw.
- What each box is to show is written down for all of them, and one string compare finds those that differ.
- **No box is offered to spare time while the view moves.** On the ring cards the glass is half a step on by then (67) and
  `ffe_wheel` reckons the beam from `[ffe_shown]`, the view before it: 3 refreshes of 995 had half of a wheel at the foot in
  each of two poses. Now 0 of 1,960. It is any table's fault, seldom seen where little moves; the mend here is this table's own.

| late images of 768, the same replayed game's count on the same tree | VGA | CGA | Hercules |
|---|---|---|---|
| ESCAPEMENT, half refresh | 1 | 1 | 0 |
| 640K, half refresh | 8 | 1 | 2 |
| ESCAPEMENT, every refresh | 75 | 109 | 94 |
| 640K, every refresh | 212 | 102 | 118 |

On 86Box, an XT with an OTI-067, half refresh: 1 image of 768 late, none of the 31 about the gap; from a present to the
image's work done 67.8k clocks in the mean (54.2k before there were props).

(No words, clips or songs of this table's yet.) **A flip with the ball on it**, section 99's way: late frames of 144, and the
game's clock in the mean and at worst.

| | VGA | CGA | Hercules |
|---|---|---|---|
| ESCAPEMENT | 0; 1.00, 1.00 | 5; 0.98, 0.89 | 4; 0.99, 0.99 |
| 640K, the same tree | 3; 1.00, 1.00 | 13; 0.99, 0.94 | 20; 0.97, 0.78 |

(`fffeel.py --table esc`; on 86Box's OTI-067 0 late of 144, the clock 1.00.)

**The split with images of different step counts** (99): the rule is the image's own, whatever steps are in it, and it holds.
The hard flip of 113.1 now goes from line 440 to 192 in 15 images, by 232, 216 and 200: 33 refreshes judged, none wrong, none late,
no view held. The sweep, at both ball rates, 64 runs: none of the other end's colours.

A launch claims, KB, all of it / as `NEEDKB` counts it: VGA 333 / 254, CGA 348 / 270, Hercules 421 / 370. `ESCAPE.FFT`
alone was 320 clusters of a 360KB disk's 354, and with the package it wanted a 720KB one, which is what the rows boot.
With everything on it: 115.5; how the two came to fit one 360KB disk: 117.

### 114.8 The plunger, and the ball on it

`esc/ROUND7.md` 9. Eight poses on every card, sprite 4 on every card (`FFZP_PLUNGER`): on the VGA the first that is not a
flipper, a plain box in the pose store (814 of the memory's 819 lines are used); on the small ones `esc/eprops.py`'s.

- **The pose**, `ffe_ride`: a ball that waits, `ceil(charge * 6 / PULL_MAX)`; let go, 7 for 0.07 s, 1 to 0.10 s, then 0; after a pull of a third
  or less 7 for 0.035 s, then 0 (`ffz_jump`; `[ffz_lt]`, the step of the launch). **Told in every image**, before the walk, and
  at once (`MUST`): the ball rides on it.
- **The ball is drawn lower**, by the chunk's `FFJ_PLDY` for the pose, after the camera (58.3). The model's does not move.
- **The view stands for the jump**, and the launch's clip gives the camera up for it (`ffz_clippl`): it left in the same image, and
  the cup was off the screen before it moved.
- While it is drawn or jumps `ffe_held` answers 2: the ball's box is a new one in many of those images.

`tests/flipper/ffs6.py`: five pulls, a tap to one held past its whole, every image's pose, ball, view and glass, three cards: 145, 137 and 126
images, none wrong, and the cup on the glass in the ball's own image. Red with the ball not lowered and the view let go.
`ffsp.py` holds the pose, the ball and the view in every image of its game too, on the VGA as well.

### 114.9 The wheels march to Mountain King (the VGA; an experiment of the owner's)

`esc/ROUND7.md` 10. While that song is heard in its full dress, `train`, `works`, `clockrim`, `floor` and `barrel` go on one tooth a beat,
2.2 a second at first and 4.1 at the end. **`FFZ_MARCH` 0 in `ffescv.inc` takes it out.**

- **The place is the sequencer's**: `FFE_FRAME` is given the song that is heard (by the table's numbers; none under a sting; 0FEh the
  music is off), its fitting, its order row and the row of that (`ff_place`, for every table; `[ffe_heard]`). Not the song that is wanted: at its
  end the look leaves up to 0.8 s before the music does.
- **A run's frame is worked out, not stepped** (`ffz_march`): the bar's rows from a table of 48 bytes, one division, then beats x steps. So a late
  image or a sting costs no beat. One row is added, for an image is seen after the sound it was made by.
- **The module is told the frames** (`FFPL_MARCH`, `FFPL_MF`), the runs' WAKE bits are off, and `RN_LEFT` is kept, so the clock has a run from where it
  stands when it is let go. Time running back and a stopped table let go too.
- **With the music off** the place is the song's own seconds, by `song_t` and the tenth's steps: so it stands with those while a ball is held.

`tests/flipper/ffs7.py` plays the song through with the ball held still: in 1,017 images every run on its beat's frame, by bars reckoned from the song's own
source; let go under a sting (103 images) and in step again after; never a step back; the glass right. Red with a bar of the table wrong.

**What it costs**: nothing that shows. The same ten games with and without it, 6,290 images of the song: 36 late, and 35. A group of
colours waits 9 images at most, with it as without.

**A CGA and a Hercules** have the great wheel's arms, the two that fling and the barrel as boxes, told every second image and written when there is time,
up to six images later: a beat would be out by as much. So they are as they were.

## 115. ESCAPEMENT's show: words, clips, music, sounds, attract

What is said and heard, and when, is `esc/eshow.py`'s, a port in whole steps of the web page's
(`web/tables/escapement/table.js`), which came of `esc/clips/ECLIPS.md` and `esc/music/EMUSIC.md`.
`tests/flipper/ffs3.py --page` holds the two together: 7,351 images of one game, dot for dot (a
bar's end within 6 dots) and sound for sound. The guest's is `ffescw.inc` (displays), `ffescs.inc`
(sound), `ffescq.inc` (attract), `ffescb.inc` (the numbers); the data `tools/ffescshow.py` makes.
What it shares with 640K's - a blink, a leg, how a show begins and leaves - is `ffshow.inc`, macros.

### 115.1 The displays

Both displays show one canvas. In this order, what stands: the game's end (its best, OVER and HIGH in
turn, 4 s each); a tilt; in the music box the song picked; in the cup what it gives; waiting,
the opening's three pages 2.4 s each, or the pull; a MESSAGE; at midnight the strokes; else the
job's bar, the job in words and the night's work in turn.

- **A message** (`SAYS` in `eshow.py`) is a page, its half seconds, a rank and what follows. The
  newest takes the place of the one that is up, unless that ranks higher and has been up under a
  second. Its time is spent only while it is seen: not under a clip, not while the table is stopped.
  At midnight only the strokes and what midnight, a tilt and the cup say.
- **A ball the box counts is held longer** (`HOLD_WAKE`), and that is when it is said: AWAKE where it did the job,
  BEGUN where the night wants more; the choice of a song comes after. A third mouse that does not end its job says
  AWAY. The job's page says BEGUN or AWAY instead when she asks for what must wait, which she does only when nothing else is left
  (`ffz_next`, `ffz_pass`). A clip of the mouse's run gives way to the hour from its eighth twelfth on.
- **The latch and the hour.** The third mouse may do a job and shut the latch at once: the
  hour is said first, then the latch, then the job.
- **53 pages** (`clips/escenes.json`), 4,873 bytes: ops as 640K's (86). A value has a number,
  `FFWV_*`; one that is no engine word is the table's to answer (`FFTH_ASK`).
- **An op looks at ONE value** to know whether what it shows has changed. Words with two that move ("0 OF 3") have a code
  of their own for it, `FFWV_COUNT`, `FFWV_WHEN`, never shown; `ffpages.pack(both=...)` refuses such words without. (A night that
  turned while the page was up left the old target standing.)
- **The ten clips** (`clips/ECLIPS.md`), 24,258 bytes, play only while the MODEL holds the
  ball, and say how far they are by the model's own clock (twelfths of a second since the
  hold began). A clip is never late and never cut. Time running back turns its eleven round and round.
- The view while a clip is up is `ffz_clippl`'s and `ffz_view`'s (114).

One thing is the page's and looks odd: `+ TURN BACK` is said when three are held already, though none is given.

### 115.2 The sound

The bank, 15 songs and stings, 80 effects are `esc/music`'s, packed by its own `emusic.py`: 12,776
bytes behind the collision map, whose chunk is 63,976 bytes of the 64,000 it may be (a ring card's
staging buffer is the chunk and 1,535 more, in 16 bits).

- **THE FITTING CANNOT BE WRONG.** A fitted song's order tables lie one behind another and
  the sequencer takes table `[fs_fit]`, unchecked: 2 to a song that has two would play what
  lies behind it. So the tool gives every fitted song `FFZM_NFIT` tables, three, the last
  one twice, and refuses a bank where a song has another number; the engine is only ever
  given 0 to 2. It costs 300 bytes.
- **The cut and its fitting are one answer.** `FFE_FRAME` returns SI high: a song's number, with
  `FFUC_CUT` (from the next bar) or `FFUC_NOW` (at once), or `FFUC_STOP`; AH is the fitting that goes
  with it, set in the same frame and before the cut. Event Horizon and 640K answer 0FFh there and are
  as they were.
- **The strength.** BH had the priority, 0 to 7; its high five bits are now an effect's strength
  in fours (WINDING grows with the pull). 0 is the effect's own.
- **Midnight wins** over the music box: a song chosen then is remembered and plays when it is over.
  Midnight plays in the dress of the song it came from.
- **A turn back** plays the backwards sting of the last song played, `sback0` to `sback2`.
- **Seven have no event**: a flipper's key down (which of the two on a key: the one in the view),
  up, the first launch, the winding every 16 steps, a joint of the rail every 24 units.

`tests/flipper/ffs5.py` holds the guest's sequencer to `emusic.py`'s `ESeq`, both arms; `ffs3.py`
what the engine asks of it at every frame to the rule.

### 115.3 Scores, letters, the game's end

The engine's own (95): the three best, the letters given with the flippers or typed, the settings
file. ESCAPEMENT has no bonus, so nothing is counted out; GAME OVER's clip plays, then the letters,
then its pages. `ffhs.py --esc`, `ffe18.py --esc`.

### 115.4 Attract

`esc/ATTRACT.md`: Event Horizon's rule and engine over 640 lines, and each leg of the pan an
hour of the night's work, from seven to twelve. The model's own state is dressed up (as 64.7), so
the hands, the owl and the job lamps need nothing. The lamps are the show's (a job's bulb lit whole): `ffz_lamps` packs
`[ffzq_lit]` while `[ffe_attr]` is not 0. A game waits 12 images at least, and the state is a new
game's as the view leaves. The pan never holds for the palette: it is in the gap twelve images.

### 115.5 Measured

Late images of 768 in the replayed game, everything on, and a flip with the ball on it (99), late frames of 144
and the game's clock in the mean and at worst:

| half refresh | VGA | CGA | Hercules | 86Box, XT, OTI-067 |
|---|---|---|---|---|
| ESCAPEMENT, `ffs2.py --late` | 1 to 2 | 3 to 5 | 7 to 9 | 2 |
| ...by `--frames`, as 114.7 counts | 1 | 3 | 10 | - |
| ...with no page held back (`FV_DHOLD` 0) | - | 3 | 4; 5 | - |
| 640K, by `--frames` | 8 | 1 | 0 to 2 | - |
| a flip, `fffeel.py --table esc` | 1; 1.00, 1.00 | 14; 0.97, 0.81 | 6; 0.99, 0.90 | 0; 1.00, 1.00 |
| ...with no page held back | - | 6; 0.98, 0.85 | - | - |

**Over the bar on the CGA and the Hercules.** A page held back (115.6) is paid in one image, and where that has a flipper or
new rows too it is late: the Hercules's five more in the game, the CGA's eight more in the flips. What is left on the CGA is
not the show's: with the words dark and the sound shut its count was the same within two. The show takes 17k clocks an image of the frame's 159k there, the song 5k, and what is over is an image
with a flipper, rows and boxes at once. As first joined it was 8 and 21. Four things were changed:

- **What a picture costs is told by its size** (`FFG_BIGPIC`: 14 counts a byte). The table of costs had 640K's 12 rows of 4
  bytes; ours are up to 24 of 8.
- **A page's turn "whether there is time or not"** (86) had 33k clocks and came ten times as often as on 640K: here it is
  one thing's worth, and put off, twice at most, where the sync is nearer than that.
- **While the view moves in a hold** (a launch, time run back) `ffe_held` answers 2, so the display's part of the frame
  keeps the whole reserve.
- **A box waits for a view that moves three lines**, six images at most (114.7).

`ffs3.py`'s own game, whose keys and stages meet nearly everything the table can say, 7,771, 6,661 and 5,551 images: late 47, 49
and 43; the words over half a second behind in 1, 0 and 17 images.

| what it adds | bytes in the file | in memory |
|---|---|---|
| the pages and the clips | 22,424 | 28,918, on the VGA with the second ball's, the ring cards behind the picture |
| the bank and the songs | 6,872 | 10,301, behind the map |
| the code | 4,834 | 6,079 |
| attract; the pages of help | 130; 2,564 | 130; none until H |

Memory a launch claims at its most, KB, all of it / as `NEEDKB` counts it: VGA 371.5 / 292, CGA 386.5 / 307,
Hercules 458 / 379 (429.5 less the shell's part, which goes there if it must).

Of `ffe_tab`'s 34,816 bytes, where a table's code goes with its head, some 3,300 are left on the VGA, as
many on the others.

ESCAPE.FFT was 359 clusters of the 354 a 360KB disk has, and 439 with the package. Section 117 has how the
two came to be on one, `escap360.img`.

**The Hercules's cover, whole.** The clips lie behind the picture's second claim there, so the first is 656
lines and the cover's map, in the 64,000 bytes that a chunk and its read may be: 1,048 too many as 114.5 had it. Two lines of
seven in it are the line above again - the rail's straights - and are one byte now, `FFCV_AGAIN` for the count
of runs: 1,560 bytes less, 11,008. A cover of one or two zones never has one, so the other two tables' files were the bytes
they had been.

### 115.6 A page changes over at one go (CGA, Hercules; every table)

A new page's rows were written as time allowed, each to the glass in the image it was made in, so for 5 to 7 images the
glass had some rows of the one page and some of the other, on 640K as here. Now what is written goes into the PICTURE as
before, and is OWED to the glass until no row of the page waits; then all of it is paid at once (`ffv_posew`,
`FV_DBEGIN`, `FV_DPAGE` in `ff6845.inc`). It is held back `FV_DHOLD` images, 8, at most, and not where the view moves or a clip
plays. A clip's end is a page's beginning too.

Images with two pages on the glass, by the glass itself (one game each): the ball waiting or the game over, 0 on the CGA, 1 image in
one page of ten on the Hercules; the ball in play, 3 to 4 in the mean, 9 at worst (a moving view, or the 8 images gone).

**Nothing owed may outlive a change of the display shown.** The spans (`ffv_dsp`) are reckoned from that display's first line
(`[ffv_dbase]`): `FV_DVIS` calls `ffv_dforget`. The first version did not, and the Hercules hung after some 4,100
images of `tests/flipper/ffs3.py`'s game, at the same place each time; with the call it runs through. (The cause was read
off the code, not caught in the act.)

### 115.7 The rule of the jobs since round 7

The job she asks for pays 20,000, the others 10,000; the cuckoo 10,000 after it. At midnight every lamp of the jobs, the cups and the keys
is dark but what counts, which flashes.

## 116. ESCAPEMENT's help pages

`esc/ehelp.py`: eight pages in the form of 640K's (66.8): the keys; the night's work; the five jobs,
two pages; the rail and its levers; the cup, the latch and time turned back; midnight;
where the shots are. (The jobs' pages say that later nights want more, what a lamp half lit is, when the box takes the next ball and
that the mice come back.)

### 116.1 Where they live on the VGA

A 640-line table leaves 179 lines of the memory's 819, and a page is 200. The page is therefore as far
down as the memory goes, line 619 (`HP_PAGE`), for every table: 21 of ESCAPEMENT's own lines are under
it while help is up, and come back from the claim. (Line 600 would have cost 40. A page of 179 lines would
have been a form of its own.) Two rules, and the tool refuses a page that breaks either:

- **No picture may be of line 619 or below**, which is the page itself.
- **A page's pictures are of ONE END.** The palette is split (111), so the page names its end in the
  high four bits of its look, `LOW` 1 or `TOP` 2, and may show that end's lines and the gap's. As a
  page turns the other end's bank goes in, in two windows, the screen black; as help shuts, the bank the
  game had. The runs of the end in view begin at their first frame, which nobody can see.

Its four colours are entries of the table's own that both ends have: 0, 20, 39, 31.

A fault this found, for a cover of more than two zones (114): `fhp_mend` took the cover's block to
begin 36 bytes before the near map, and made the map again from the wrong place. `[ffv_cvb]` says where
the block is.

`tests/flipper/ffs4.py --pages` opens help from four states and holds every page, on the glass and in
the card's memory, to `sim/ffhelp.py`'s own drawing, every colour to its end's.

## 117. A packer of its own (2026-12-24)

ESCAPEMENT and the game were 405 clusters of a 360KB floppy's 354. **Every chunk of a table and every part of
`FLIPPER.O88` is packed by `tools/ffpack.py` now**, and unpacked by `ffunz.inc` in the spine: 317.
Nothing the player sees or hears has changed. `docs/plans/floppy-flipper/esc/FIT.md` has every
idea that was measured first.

### 117.1 The format

Matches and Huffman codes, a bit stream; `tools/ffpack.py`'s head has every field, and its `unpack` is the
reference. What makes it small: **an offset that is met often has a code of its own**. A painted, dithered picture's matches
have some sixty offsets (2, a line, a line and two aside), and each is 3 to 8 bits where LZ4 writes 16.
So it packs better than deflate and near LZMA: ESCAPEMENT's chunks are 324,000 bytes by LZ4, 252,000 by deflate,
219,000 by LZMA and 238,000 by this.

- No code is over 8 bits. A literal or an offset too rare for one has a way to be written whole.
- A stream ends in at least 9 bytes of the output as they are. With them it can be unpacked OVER ITSELF, its end where
  the output's is, as an LZ4 stream could (`tools/fftable.py`'s groups and `op_fetch` rest on it: `ahead`).
- A chunk that would be no smaller is stored as it is (`FFDF_PACKED` 0).

### 117.2 The parse weighs clocks

The packer knows what the unpacker takes (`CLOCKS`: a literal 122, a copy 440 and 18 a byte, ...) and what a byte costs a
launch, 640 clocks: 85 microseconds to read it and 49 for its place on the disk at the owner's 20KB a second
(102.2). It chooses the literals and copies that cost least by both. Told a copy cost 265, as first
reckoned, it made ESCAPEMENT's file 5KB smaller and a VGA's launch 1.2 s slower.

### 117.3 The unpacker

On an 8088 the bytes of an instruction are what it costs, so its loops are written for few of them (the head of
`ffunz.inc`). By MartyPC, clocks an unpacked byte: a picture's band 75 to 100, a map 53, code and words 125 to 135; LZ4's
were 55 in the mean. A chunk's tables are 60,000 to 200,000 clocks to make.

1,300 bytes of code and 1,809 of tables: the spine is 2.7KB bigger. No claim of a launch has changed.

### 117.4 What a bad disk can do to it

Bytes off a disk are hostile, and with no press of "Reload tables" a chunk is not added up, but for the
table's code, and the head before it (85.5). The rest have the unpacker. So:

- **no byte is written past the size asked for**: the loops run while four literals and the longest coded copy still fit, and
  from there on a symbol at a time, each copy held to the end. A copy over 126 bytes always is;
- **none is read past the stream**: no symbol begins past the tail's first byte, and the tail is as long as a
  symbol can be. SI is not looked at in the loops: a symbol takes four bytes of the stream at most for each it makes, so a quarter
  of what is left says how far they may run (`.near`);
- none is read from before the output's first byte;
- every symbol makes a byte or refuses, so it ends.

Bytes that are wrong and unpack are looked at where they say how much is written: the ring cards' ball has its lines in
its own head, and `ffl_sizes` refuses none, or more than a segment holds (21 and 56), before a claim is made of them.

`tests/flipper/ffunz86.py` (row `flipper-unpack`) runs it under Unicorn: every stream of the build, whole, and 1,200 damaged ones, with
a watch on every address it may not touch; `--break offset`, `end` and `source` take a check out, and it goes red.
It found four holes in the first version: codes longer than their length, a copy of no bytes, a tail longer than the stream, and
an offset from before the start.
`tests/flipper/ffhurt.py` (rows `flipper-hurt-*`) puts a wrong byte in a chunk of each kind and presses Enter: "Table damaged", in the
window, every claim given back, a band of the VGA's picture inside the bracket too. And with a bit wrong that the unpacker does
not notice, in the code, in a chunk's place in the directory, and in the CGA ball's lines.

### 117.5 Measured

Guest seconds, MartyPC, Enter to the first frame (`tests/flipper/ffload.py`, one run each; the place of a file's runs on the
disk's cylinders is worth up to half a second either way), the tree at 7f172710f by itself and with this section. ESCAPEMENT's LZ4 file
was on a 720KB disk, the others and all of now on 360KB ones.

| LZ4 / now | at once | of it reading | unpacking | ready | reading | unpacking |
|---|---|---|---|---|---|---|
| Event Horizon, VGA | 21.8 / 20.9 | 11.0 / 7.3 | 3.8 / 7.6 | 16.0 / 15.2 | 9.2 / 6.2 | 3.5 / 5.7 |
| Event Horizon, CGA | 14.5 / 15.0 | 6.8 / 5.1 | 2.0 / 5.0 | 9.0 / 9.3 | 5.0 / 3.8 | 1.7 / 3.2 |
| Event Horizon, Hercules | 18.4 / 18.0 | 8.3 / 6.0 | 2.4 / 5.8 | 12.3 / 12.6 | 6.5 / 4.8 | 2.1 / 3.9 |
| 640K, VGA | 23.4 / 22.5 | 12.0 / 8.4 | 4.1 / 8.4 | 17.4 / 16.2 | 10.0 / 6.8 | 3.8 / 6.3 |
| 640K, CGA | 13.3 / 14.3 | 6.2 / 4.9 | 1.8 / 4.7 | 7.7 / 8.4 | 4.1 / 3.5 | 1.5 / 2.7 |
| 640K, Hercules | 16.7 / 16.4 | 7.4 / 5.6 | 2.1 / 5.3 | 10.3 / 10.4 | 5.3 / 4.2 | 1.9 / 3.3 |
| ESCAPEMENT, VGA | 27.1 / 25.9 | 15.6 / 10.7 | 4.4 / 9.6 | 21.2 / 19.7 | 13.6 / 9.0 | 4.1 / 7.5 |
| ESCAPEMENT, CGA | 16.6 / 16.1 | 9.2 / 6.3 | 2.1 / 5.4 | 11.3 / 10.3 | 7.2 / 4.6 | 1.8 / 3.5 |
| ESCAPEMENT, Hercules | 21.4 / 20.8 | 10.9 / 8.3 | 2.5 / 6.4 | 15.2 / 14.8 | 8.9 / 6.6 | 2.3 / 4.5 |

A VGA reads 3 to 5 s less and unpacks 2 to 5 s longer. (At once, "now" has the game's own parts in its unpacking and LZ4 has not: the
kernel unpacked them.) Of the small cards 640K's CGA is the slowest against before, 1.0 s at once and 0.6 ready; no other loses
over half a second, and ESCAPEMENT gains on all three. The files are 66 to 83KB smaller: the owner's measure would allow 3 s and more.

**On 86Box** (`tests/flipper/ffsplit.py`; the LZ4 disk of e40578ac0 against this section with 117.8 in it; the VGA two runs, their mean, the small cards
one), two machines of 4.77 MHz: an IBM 5150 with its BIOS of 1982, as the owner's, and an IBM XT with that of 1986. The VGA is an OTI-067, whose wait
states make the copy to the card 2.2 s where MartyPC has 1.5; the unpacking is MartyPC's to a hundredth.

| Enter to the first frame, LZ4 / now | 5150, at once | 5150, ready | XT of 1986, at once | XT, ready |
|---|---|---|---|---|
| Event Horizon, VGA | 21.8 / 21.2 | 16.3 / 15.5 | 22.8 / 21.2 | 18.1 / 16.4 |
| 640K, VGA | 23.7 / 23.5 | 17.9 / 17.1 | 23.6 / 23.7 | 18.1 / 17.6 |
| ESCAPEMENT, VGA | 27.6 / 26.5 | 21.9 / 20.6 | 27.6 / 26.4 | 21.7 / 20.5 |
| Event Horizon, CGA | 13.8 / 14.7 | 9.0 / 9.3 | 13.9 / 14.6 | 8.9 / 9.3 |
| 640K, CGA | 12.8 / 14.1 | 7.8 / 7.9 | 12.7 / 14.0 | 8.7 / 8.9 |
| ESCAPEMENT, CGA | 16.3 / 16.1 | 11.0 / 10.6 | 17.2 / 15.8 | 12.1 / 10.0 |
| Event Horizon, Hercules | 17.4 / 18.0 | 11.9 / 12.5 | 18.7 / 18.9 | 13.9 / 13.4 |
| 640K, Hercules | 15.9 / 16.4 | 10.3 / 10.3 | 17.1 / 16.0 | 11.1 / 10.1 |
| ESCAPEMENT, Hercules | 20.6 / 20.6 | 15.0 / 14.6 | 21.7 / 21.6 | 15.8 / 15.6 |

| VGA, 5150: reads, unpacking, the copy to the card | LZ4, at once | now | LZ4, ready | now |
|---|---|---|---|---|
| Event Horizon | 10.2, 3.8, 2.2 | 6.9, 7.6, 2.2 | 8.8, 3.5, 2.2 | 5.8, 5.7, 2.2 |
| 640K | 11.4, 4.1, 2.2 | 8.3, 8.5, 2.2 | 9.8, 3.8, 2.2 | 6.8, 6.3, 2.2 |
| ESCAPEMENT | 15.3, 4.4, 2.2 | 10.5, 9.7, 2.2 | 13.7, 4.2, 2.2 | 9.2, 7.6, 2.2 |

On a VGA no launch is slower than by LZ4 by more than 0.1 s, and most are a second faster. On a CGA Event Horizon and 640K are 0.7 to 1.3 s
slower at once and 0.1 to 0.4 ready, on a Hercules 0.6 at the most; ESCAPEMENT is slower nowhere.

**Every byte a launch loads is what it was**: `ffload.py --save` on the one tree and `--against` on the other, three tables on
three cards, 266,045 to 487,222 bytes each.

| clusters | LZ4 | now |
|---|---|---|
| Event Horizon and the game, of 354 | 323 | 252 |
| 640K and the game | 321 | 250 |
| ESCAPEMENT and the game | 405 | 317 |
| all three and the game, of 713 | | 661 |

Memory: what a launch claims is the same to the byte on all nine. The spine is 2.7KB bigger, so 2.5KB less is free: in play on a 640KB machine 45KB at the
least (640K on a Hercules), 47.5 before. On a 512KB machine with a CGA all three tables play.

### 117.6 The build

The same bytes on every host: whole numbers throughout, and `flipper-unpack` holds the made streams' sum. It wants
numpy, as the table tools do; `flipper.o88` did not before. What is packed is kept in `build/ffpack` by its input's
sum and the packer's, so a build that changed a table's code packs that chunk alone. A clean `make flipperdisk` is
127 s on four cores where it was 71; with everything kept, 25.

The disks are section 1's: `escap360.img` is ESCAPEMENT and the game, `flip-720.img` all three tables
and the game on one 720KB floppy, 661 clusters of 713. The settings and
every table's scores are ONE file of 1,020 bytes, a cluster (95.4), whatever is on the disk.

The parts go through `os88pkg.py --part-packer` and the parts standard's `OP_UNPACKER` (SPEC.md 20.12.7.8). Every other
package is byte for byte what it was.

### 117.7 Offered, and not built

- The sines' quarter (102.6): 1.4KB off each file still, for 45 bytes of the spine.
- One set of tables for the picture's five bands: 0.1 s of a VGA's launch, about as many bytes lost as gained.
- Unpacking where source and output are one segment without the two changes of DS: 0.1 s, for 60 bytes.

### 117.8 The disk's motor (2026-12-24)

The BIOS lets a floppy's motor turn 37 ticks after a read, 2.03 s, and unpacking a group of chunks takes longer than that now (3.8 s
between two of 640K's reads). So the motor stopped, and **the BIOS of 1986 waits a second for it at the next read**; the 640K session
met it as a launch 3 s longer. A 5150's BIOS of 1982 does not wait, nor GLaBIOS's, which MartyPC runs, so none of our
figures had it. (No emulator here models the spindle running up: a real 5150 may have lost something by it.)

While a launch unpacks a chunk the BIOS's count stands (`ff_unz`): 0040:0040 is put at 255 and then back to what it was. In time:

| XT of 1986, VGA | before the mend, at once | after | before, ready | after |
|---|---|---|---|---|
| Event Horizon | 23.6 | 21.2 | 17.3 | 16.4 |
| 640K | 26.9 | 23.7 | 21.0 | 17.6 |
| ESCAPEMENT | 27.4 | 26.4 | 21.6 | 20.5 |

- **The kernel reads that count too**: with the motor turning it takes the disk for the same one (SPEC.md 18.9.1). So it is held in a
  launch alone (`[ff_lnch]`), which asks for no disk; not while "Reload tables" unpacks what it checks, for the player is about to
  change it. And what is put back is what was left, not 37: the time that is not unpacking counts as it did.
- Not for a disk that cannot be changed (`[ff_fixed]`), nor where no motor turns (0040:003F), nor in protected mode.
- Every way out of a launch has the count as the BIOS would have it, for it is held inside one call.

`tests/flipper/ffmotor.py` (row `flipper-motor`) reads the count at each int 13h call of a launch: never 0, never over 37.
