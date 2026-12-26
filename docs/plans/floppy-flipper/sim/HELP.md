# Event Horizon: the help screens

> The page this file speaks of was `sim/flipper.html`, with `ffattract.js`, `ffhelp.js` and
> `web_check.js`; since 2026-12-23 it is `../web/` (`web/tables/event-horizon/table.js`, checked by
> `web/webcheck.js`). The rule below is the same.

The owner asked for them (2026-12-22): "When they hit H, show a set of help
screens they can page through. ... reuse [the table's artwork] so we don't
store hundreds of k of help artwork? Aka, 'draw this rect of the board at
this spot on screen' and then text beside/above/below/etc that art - with,
if needed, something else drawn on top of said art to highlight/point out
the thing the help is talking about. One screen of basic controls, and then
a walkthrough of all of the table's features and modes."

A table's help is ONE CHUNK of a few kilobytes: words, and the places on the
table to show. No picture is stored. `ffhelp.py` writes it (`help.json`,
`chunk`) from named features of the layout and the props, so it follows the
art; `ffhelp.py decode`, the mock-ups under `../art/help/` and the page's
viewer (`ffhelp.js`) all read the BYTES below and nothing else, so what they
show is what the bytes say.

## The pages, and what they cost

| | page | picture (world pixels x lines) | letters |
|---|---|---|---|
| 1 | The keys | the flippers and the plunger, 320 x 64 | 188 |
| 2 | The plunge and the skill shot | the top lanes, 320 x 40; the plunger and its brass marks, 48 x 56 | 391 |
| 3 | The ramp | its mouth, its track and the upper flipper, 144 x 168 | 259 |
| 4 | The black hole | the hole, the jackpot lamp, the locks, 144 x 160 | 240 |
| 5 | The five modes | the mode lamps, 320 x 40 | 384 |
| 6 | HORIZON and the locks | the bank, 88 x 96; the upper flipper, 88 x 64 | 323 |
| 7 | The Singularity | the hole and the three locks, 128 x 96 | 350 |
| 8 | Orbits and spinners | both lane feet and arrows, 320 x 96 | 245 |
| 9 | Bumpers, wormholes, the moon | the top of the table, 320 x 80 | 237 |
| 10 | Round the flippers | slingshots, lanes, kickback, 320 x 104 | 208 |
| 11 | Bonus, tilt and aiming | the lower display and the ladder, 144 x 72 | 400 |

**4,931 bytes** as the engine holds it (4,166 of them words); **3,534 bytes
packed** by `tools/os88lz.py` as `tools/fftable.py` packs a stored chunk -
four 1 KB clusters at most, of the 37 the 360KB disk has free. 13 pictures,
9 boxes, 23 tags, 81 runs of text. A page is 315 to 589 bytes. (Page 2 was
rewritten for the plunger's notches and the one ball save a ball, and page
3's box is the ramp's whole sill, post to post: 4,362 and 3,173 before.)

The words are `RULES.md`'s - with no word that names a colour, because the
ramp is violet and the jackpot lamp pink on one card of three - and the keys
are the engine's own
(`apps/flipper/ffeng.asm ffe_keys`, FLIPPER-SPEC 8.3, 21, 22). The mock-ups
(`../art/help/help-vga.png`, `help-cga.png`, `help-herc.png`) are every page
on each card, drawn by `ffhelp.py render` from the decoded chunk and from the
table as `ehart.py` paints it for that card.

## The grid

A page is laid out on **40 columns by 24 rows** of character cells. Row 0
is the page's title, rows 1 to 22 the body, row 23 the foot line.

| | VGA | CGA | Hercules |
|---|---|---|---|
| the screen | 320 x 200 | 320 x 192 | the 640 x 312 field |
| a cell | 8 x 8 | 8 x 8 | 16 x 13 lines |
| the grid's first line | 4 (192 lines centred in 200) | 0 | 0 |
| a world pixel | 1 pixel | 1 pixel | 2 pixels |
| a world line `y` | line `y` | line `y` | line `H(y) = y * 39 / 25`, rounded down |
| a character | 8 x 8 | 8 x 8 | 16 x 12: each bit two pixels; rows 0, 2, 4, 6 of the glyph on two lines each, rows 1, 3, 5, 7 on one (line offsets 0, 2, 3, 5, 6, 8, 9, 11); the cell's thirteenth line is ground |
| ground, text, accent, mark | DAC 240, 241, 242, 243 | black, white, cyan, white | black, white, white, white |

- **VGA's four colours** are entries 240 to 243, spare in every table's
  palette (FLIPPER-SPEC 4). The chunk carries their values, so a table picks
  its own; they are written when help opens and nothing has to be put back.
  Nothing is borrowed from the table's 64, the display's or a lamp's.
  Event Horizon: ground black, text 52 54 58, accent 63 50 20 (the display's
  gold), mark 20 63 30 (a green the table does not use).
- **CGA** has the table's own four (black, light cyan, light red, white).
  The mark is WHITE: red was tried, and a red box on the accretion disk and
  red chips on the slingshots were lost.
- **Hercules** has one bit. Names in the words are in capitals on every card
  so that they still stand out there.

## The items

A page is a list of items, drawn in the order they are listed, on a screen
first cleared to ground.

| item | what it draws | why it is carried |
|---|---|---|
| `PICT` | a rectangle of the table at a cell | the owner's "draw this rect of the board at this spot" |
| `TEXT` | words from a cell, with line breaks, three colours and the chip | the words |
| `BOX` | an outline round a rectangle of the last picture | points at a thing with its own shape; one item marks a whole bank or a lane mouth |
| `TAG` | one character on a filled cell, over the last picture | a number the words can use ("the arrow [2] blinks"); also carries an arrow glyph. It is `TEXT`'s character routine with the colours swapped, at a pixel place |

There is no line or free arrow (a routine of its own on each card), no
scaling, and no blinking: a page is drawn once and stands.

**`PICT`** copies `w` cells by `h` world lines of the table, from world
pixel `x` (a multiple of 8) and world line `y`, to the cell `col`, `row`.
Source and destination are both on 8 world pixels, so the copy is whole
bytes on every card (two addresses of four planes on VGA, two bytes on CGA,
two on Hercules). On Hercules it is lines `H(y)` to `H(y + h) - 1` of the
picture, put down from line `row * 13`: at most 13 lines a row of cells, so
a picture never runs under the row below it, and up to half a line a row is
left as ground under it (11 lines under the tallest here).

The source is **the table's picture as the card holds it when help opens**,
with two things done first:

- the **lamps the page lists are lit and every other lamp is dark.** On VGA
  that is the two DAC entries of each lamp. On CGA and Hercules each
  lamp's pose is in the picture, so the page's list becomes "what each lamp
  wants" and the wheel's full walk puts it into the picture before the
  copies (the switch attract uses for its show, `ATTRACT.md`); when help
  shuts, the rules' states are wanted again and a full walk
  (`ffe_pdirty`) puts them back. If that is too dear, a card may leave the
  lamps as the game has them: the boxes and tags still point, and no page's
  words depend on a lamp being lit;
- **the ball is not in it.** On CGA and Hercules it never is (it is on the
  glass only). On VGA its box is restored from the save area before the
  first copy, and composed again when help shuts.

The flippers, the moon and every pixel prop are in the picture as they
stand (the mock-ups show the flippers at rest, which is how a ball in play
usually leaves them); the displays show whatever they showed. The table's
64 colours are at full while help is open: a mood (Lights Out) is lifted
and comes back on shutting.

**`TEXT`** draws characters from cell `col`, `row`, each in its cell, its
glyph in the current colour on ground. Bytes:

| byte | meaning |
|---|---|
| 20h-7Eh | the OS's 8 x 8 glyph of that code (`OSAPI_FONT_GLYPHS`, which answers 32 to 126; copied before the display mode is entered, as WireBall does) |
| 80h up | the table's own glyphs, carried in the chunk: here 80h left arrow, 81h right, 82h up, 83h down (code page 437's, as `tools/cp437font.py` draws them) |
| 0Ah | the next row, back at the item's column |
| 01h, 02h, 03h | from here: the text colour, the accent, the mark's |
| 04h | from here: the CHIP - ground on the mark's colour, which is how a `TAG` is drawn, so a number in the words looks like the number on the picture |
| 00h | the end |

A run begins in the text colour. A space draws nothing. No text item lies
on a picture or on another (`ffhelp.py` refuses the page).

**`BOX`** draws the outline of the world rectangle `x0, y0` to `x1, y1`
(`x1` and `y1` are just outside it) in the last `PICT`'s place: a ring of
the mark's colour one world pixel thick, and a ring of ground just inside
it, so it shows on any art. `x0` and `x1` are multiples of 4 world pixels:
on every card an upright is then the first or the last pixel of a byte and
the ground ring the next one in - plane 0 and plane 3 of an address on VGA
(ground: planes 1 and 2), masks C0h and 03h on CGA and Hercules (ground:
30h and 0Ch) - with no shift. A horizontal is one of the card's lines, with
the ground line under or over it.

**`TAG`** draws one character as a chip (ground on the mark's colour) with
its top left at world pixel `x` (a multiple of 8) and world line `y` of the
last `PICT`.

A world point `(x, y)` of the last `PICT` is on the screen at

    VGA, CGA    col * 8 + x - px,         first line + row * 8 + y - py
    Hercules    col * 16 + 2 * (x - px),  row * 13 + H(y) - H(py)

where `px`, `py` are that picture's own `x`, `y`. Every box and tag lies
inside its picture (the tool refuses one that does not).

## The bytes

One chunk for every card. Id 28, `FFC_HELP`, card 255, stored
packed.
Words are low byte first; offsets are from the chunk's first byte.

    +0    byte    1 (this format)
    +1    byte    N, the pages
    +2    byte    G, the table's own glyphs (text codes 80h to 80h + G - 1)
    +3    byte    0, or 1: the VGA's four are entries of the table's own palette, four bytes at +4
    +4    12 bytes  the VGA's ground, text, accent and mark: red, green, blue of 0-63 each (DAC 240-243)
    +16   word    where the foot line's text is
    +18   N words   where each page is
    +18+2N  G x 8 bytes  the glyphs: eight rows each, top first, bit 7 the left pixel
    then the foot line (text bytes as in TEXT, 00h), then the pages

    a page:
          byte    L, the lamps it wants lit
          L bytes   lamp numbers (the engine's, 0 to 43)
          items, each beginning with its kind, until a kind of 00h:

          01h PICT   byte col, byte row, byte x / 8, word y, byte w (cells), byte h (world lines; a multiple of 8)
          02h BOX    byte x0 / 4, word y0, byte x1 / 4, word y1
          03h TAG    byte x / 8, word y, byte character
          04h TEXT   byte col, byte row, bytes..., 00h

The title is a page's first `TEXT` (at 0, 0, in the accent). **The foot
line** is drawn by the engine on every page: the chunk's foot text at
column 0 of row 23 in the accent - Event Horizon's is the left and right
arrows and ` or flippers: page  H/Esc: back`, 33 columns of the 34 it may
have - and the page number in columns 35 to 39 as `PP/NN`: the page (from 1)
right-aligned in two columns, a slash, the count left-aligned in two.

## Opening, turning, shutting

- **H** opens help from a game - whatever its state: a ball in flight, a
  ball held under a clip, the bonus, a pause - and from attract. (H is the
  scripted path's half-speed toggle in the engine today, `FFS_SLOW`: that
  has to move.)
- **The game stands exactly as under the pause** (FLIPPER-SPEC 21): no step
  of the model is taken, so every clock read off it - the rules', a clip's,
  a message's, the blink - stops and goes on without a lurch; the camera
  does not move; attract's clock does not count. The palette's cycles turn,
  so the pictures are alive. Sound is as under the pause.
- **It opens at the page it was last shut on** (the first, the first time).
- **Left arrow, Left Shift or Z** turns back a page; **Right arrow, Right
  Shift, slash or M** turns on. Past the last page is the first, and before
  the first the last. A page turns on a key's press, once.
- **H or Esc shuts it.** Under help Esc is help's and does not leave the
  game. Every other key is taken and does nothing: nothing typed under help
  reaches the game, the plunger or a setting. A key's RELEASE is still the
  game's, so a flipper held when help opened and let go under it is down
  when the game goes on.
- **Shut**, the picture is the game's again: the lamps as the rules have
  them, the view where it was, the display's rows, the ball. On CGA and
  Hercules that is the whole view written again (the ring was drawn over).

## What the engine has to add, and what will be awkward

1. **A screen to draw on.** CGA and Hercules draw straight onto the glass
   (the start address put to 0 first) and write the view back on shutting:
   96 rows, about 400k clocks, or 78 rows, about 620k (FLIPPER-SPEC 49's
   figures for a cut) - a seventh of a second, once. **VGA has no 200 spare
   lines today, and this is the part I could not settle.** After the
   table's 600 lines VRAM has 219 more, and they are full (FLIPPER-SPEC
   16.4): 72 lines of compose buffer and save areas with prop poses beside
   them, then the pose store from line 672 to the end. A page built at
   lines 600-799 overwrites nearly all of that. The buffer and the save
   areas need not survive (nothing is composed under help, and the ball is
   put back from the model); the poses must. So either they are copied out
   to memory and back (lines 672-799 of the store are 40,960 bytes and the
   poses beside the buffers about 18,000: one claim of under 64KB, asked for
   when H is pressed and given back on shutting, with help refused in a
   line on the display if it cannot be had), or their two `ART` bands are
   read from the table file again when help shuts (two reads and two
   unpackings: some seconds on an XT's floppy, and the disk must be in the
   drive). Neither was tried. A third way, not costed: build the page in
   the table's own lines under the view and read those bands back instead.
2. **The copy.** VGA to VGA by the latches, two addresses a cell; RAM to
   the glass on the others. A page's pictures are 10k to 33k world pixels.
3. **An 8 x 8 character routine for each card**, opaque, with a chip form:
   the one new drawing routine (the display module's fonts are 5 x 7 and
   3 x 5 dots and are not these). 188 to 400 letters a page. On VGA a glyph
   row is two addresses under four map masks; the game is stopped, so its
   time does not matter, but a page will take some tenths of a second to
   appear on an XT and is seen being drawn. And **760 bytes of glyphs**
   copied from `OSAPI_FONT_GLYPHS` before the bracket.
4. **The lamps a page lists** on CGA and Hercules (above): the wheel's walk
   against a fixed list, twice a page turn at worst. The one part that may
   be dropped.
5. **Where the chunk lives.** 4,440 bytes in memory while help is open: kept
   from launch, or read when H is pressed (one read, about 400 ms on the
   XT, and the game's disk must still be in the drive).
6. **The keys**: H, Esc and both arrows on their press; H's old meaning
   moved; Esc and F not leaving while help is open.

## Checked on the page

`node sim/web_check.js` (the lines that begin `help`): every picture is on
the table and on the 8-pixel grid, every box and tag inside its picture, and
none of the 3,225 letters lies on a picture, on another letter or off the
grid; help opened three times in a robot's game - with a ball in flight, with
a ball held under a clip, and later in play - paged forward through all of them
and round to the first, back four, with flipper keys and arrows, shut with
Esc and with H: the model, the camera, the clip, the message and every
prop's clock were byte for byte what they were before, and thousands of
frames later the game and a twin that never opened help are the same game;
opened from attract, attract's clock and view stand and go on after.

A Chromium run of the built page (keys as the browser sends them) opened it
from attract and from a game, turned pages with the arrows, Left Shift and
slash, and shut it with Esc and with H, with no console message.

## Not done

- The mock-ups use the ROM's 8 x 8 set (GLaBIOS's, from the image MartyPC's
  build fetches: what an XT under test shows). No ROM is in the tree, so the
  page's viewer draws with `fonts/tallx.f8`, the repository's own face; the
  two differ in shape, not in size.
- (The game draws them since FLIPPER-SPEC 66, held to this drawing pixel for pixel.) The
  mock-ups are what the bytes
  ask for, pixel for pixel, on each card's own picture of the table.
