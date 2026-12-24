# Event Horizon: the skill shot's page on the display

> The page this file speaks of was `sim/flipper.html`, with `ffattract.js`, `ffhelp.js` and
> `web_check.js`; since 2026-12-23 it is `../web/` (`web/tables/event-horizon/table.js`, checked by
> `web/webcheck.js`). The rule below is the same.

The owner, after the fifth play test (2026-12-22): "'Plunge for the blinking
lane' - I can't see which lane is blinking, so can that show like 'Plunge
for' and then three lanes, one of which is lit, on the lower led display?"
The top lanes are 500 lines above the plunger and are never on the screen
while the ball waits on it.

This is what `ffui.js` does (`skillPage`, `drawSkill`, `plungerPull`, and two
lines of `steps`), written so that an engine can port it without reading the
JavaScript. `web_check.js` reads the page back off the display's dots on every
frame it is up, in an autoplay and in 47 staged pulls, and follows each
plunged ball to the lane the page said it would go to.

## Words

- A **dot** is one of the display's 64 x 24, at a **level** 0 to 3: the
  clips' levels, display shades 0, 5, 10 and 15 (DAC 80, 85, 90, 95).
  Dot (x, y) is column x from the left, row y from the top.
- A **step** is a step of the model; `t` is its step count (`S.t`).
- `BLINK` is the lamps' half period in steps: 23 at 140 steps a second
  (the page's `BLINK_STEPS`, the engine's `FFJ_BLINK`, which is the same
  number scaled to the card's rate).
- **At rest on the plunger** is `CLIPS-RULE.md`'s test, in `ST_PLAY`:

      state == ST_PLAY  and  gate != 0  and  y > plunger.rest_y - PL_REST  and  -64 < vy < 64

- The **pull** is the plunger's pose, 0 to 8 (0 at rest):

      pull = 0                                        if charge == 0
      pull = (2 * charge + PL_STEP - 1) / PL_STEP     whole; PL_MAX is 4 * PL_STEP

  and the **notch** of a pull that is not 0 is `(pull - 1) >> 1`, 0 to 3 -
  which is the model's own `(charge - 1) / PL_STEP`, where the launch it will
  make goes. (`PL_STEP` is `4 * PL_SUB`. The model's launch is one of four a
  notch, by the **place** `((charge - 1) / PL_SUB) & 3` - four ways to the
  same lane. The page does not show the place: the aim stands still while a
  pull crosses a notch, and the plunger's pose changes half way through it.)

## When the page is up

Each step, after the model's step and after the clip's rules:

1. **A plunger being drawn ends a clip**: if a clip shows, the state is
   `ST_PLAY` and `charge > 0`, the clip stops this step. (New, and it is
   `CLIPS-RULE.md`'s step 4b. The launch's clip is two seconds at every
   serve and a pull is over in one: without this a player who pulls at once
   never sees the page.)
2. **The page is up** when no clip shows and the ball is at rest on the
   plunger. It is asked afresh every step and holds nothing.
3. **While the page is up there is no message**: the message showing is
   taken down and the queue emptied, every step. ("BALL SAVED - PLUNGE
   AGAIN" otherwise came up after the ball had been plunged.) The status
   page that takes turns with the objective on the engine does not take its
   turn either: the page stays.

So, in order, after a serve: the launch's clip (2.0 s, or until the plunger
is touched), then the page, until the step the ball is let go. That step the
ball is no longer at rest: the page is down and the words are back, and
while the ball climbs the lane (objective 1, the plunge, still holds) the
two lines are **SKILL SHOT / BLINKING LANE** - the skill shot's own words,
which they stay once the gate has shut behind the ball. (They were PLUNGE
FOR THE / BLINKING LANE.) A ball that comes back down the lane and lies
still brings the page back.

## What it shows

*(In the game everything stands as section 107 of FLIPPER-SPEC has it, since 2026-12-24: the score on
rows 1 to 7, the rule on 9, the words on 11 to 15 and in the middle by their dots, the cells seven
rows high on 17 to 23. The rows and the pictures below are the game's now; `ffui.js` keeps its own words' rows.)*

The score and its rule stay. The page is rows 11 to 23, on the one canvas both displays show.

| rows | |
|---|---|
| 1-7 | the score, 5 x 7 (unchanged) |
| 9 | the rule (unchanged) |
| 11-15 | `PLUNGE FOR` in the 3 x 5 font at level 3: line A, sixteen columns, the words in columns 3 to 12 (`"   PLUNGE FOR   "`), so their first dot is x = 12 |
| 16-23 | the three top lanes: three **cells** of 16 x 8 dots, the first row of each dark, at x = 8, 24 and 40 - lane 1 (the table's LEFT lane, `skill_lane` 0), lane 2, lane 3 - and dots 0 to 7 for the arrow; dots 56 to 63 dark |

**The mode's clock (row 23) is not drawn while the page is up.** A mode
can be running (a ball saved, or served after a lock, with a mode on); its
clock comes back with the words.

### A lane's cell

Which lane is wanted is `skill_lane` (0, 1, 2: set at the serve, and it does
not change while the ball waits; the page reads it every time it draws all
the same). `lit = (t / BLINK) & 1` - the very test that lights the lane's
lamp on the table, so the page and the lamp pulse together.

| the lane is | its cell |
|---|---|
| not the wanted one | `hollow`: an outline at level 1, empty |
| the wanted one, `lit` = 1 | `bright`: filled at level 3 |
| the wanted one, `lit` = 0 | `dim`: the outline at level 3, filled at level 1 |

**The wanted lane is the only one that is ever filled**, in both halves of
the blink, so it can be told at any instant and on a card with one bit a
pixel (where a level is a dot's size): filled against hollow is a shape, not
a brightness. The blink is the fill going from level 3 to level 1 and back,
`BLINK` steps each: about a sixth of a second (164, 167 and 170 ms at 140,
120 and 100 steps a second).

The six pictures, a digit a dot, and as the canvas's bytes - four dots a
byte, the first dot in the two HIGH bits, a level as it is (the layout
`ffdmd.inc`'s `fd_font3` and `fd_setrow` use, read from that file and not
run):

    hollow                              hollow, aimed
    0000000000000000    00 00 00 00     0000000000000000    00 00 00 00
    0001111111111000    01 55 55 40     0001111111111000    01 55 55 40
    0010000000000100    04 00 00 10     0010000330000100    04 03 C0 10
    0010000000000100    04 00 00 10     0010003333000100    04 0F F0 10
    0010000000000100    04 00 00 10     0010003333000100    04 0F F0 10
    0010000000000100    04 00 00 10     0010000330000100    04 03 C0 10
    0010000000000100    04 00 00 10     0010000000000100    04 00 00 10
    0001111111111000    01 55 55 40     0001111111111000    01 55 55 40

    bright                              bright, aimed
    0000000000000000    00 00 00 00     0000000000000000    00 00 00 00
    0003333333333000    03 FF FF C0     0003333333333000    03 FF FF C0
    0033333333333300    0F FF FF F0     0033330000333300    0F F0 0F F0
    0033333333333300    0F FF FF F0     0033330330333300    0F F3 CF F0
    0033333333333300    0F FF FF F0     0033330330333300    0F F3 CF F0
    0033333333333300    0F FF FF F0     0033330000333300    0F F0 0F F0
    0033333333333300    0F FF FF F0     0033333333333300    0F FF FF F0
    0003333333333000    03 FF FF C0     0003333333333000    03 FF FF C0

    dim                                 dim, aimed
    0000000000000000    00 00 00 00     0000000000000000    00 00 00 00
    0003333333333000    03 FF FF C0     0003333333333000    03 FF FF C0
    0031111111111300    0D 55 55 70     0031110000111300    0D 50 05 70
    0031111111111300    0D 55 55 70     0031110330111300    0D 53 C5 70
    0031111111111300    0D 55 55 70     0031110330111300    0D 53 C5 70
    0031111111111300    0D 55 55 70     0031110000111300    0D 50 05 70
    0031111111111300    0D 55 55 70     0031111111111300    0D 55 55 70
    0003333333333000    03 FF FF C0     0003333333333000    03 FF FF C0

### The aim

While the plunger is drawn the page shows where that pull would send the
ball, and the model's launch makes it true (`checks.py` (n): every length of
pull, at 140, 120 and 100 steps a second - all four places of a notch go to
the notch's lane):

| notch | a pull of (140 a second) | the ball goes to | the page shows |
|---|---|---|---|
| none (`pull` 0) | - | - | no aim |
| 0 | 1-40 steps, 0-286 ms | top lane 3, the right | the aim in cell 3 |
| 1 | 41-80, 286-571 ms | top lane 2, the middle | the aim in cell 2 |
| 2 | 81-120, 571-857 ms | top lane 1, the left | the aim in cell 1 |
| 3 | 121 steps on, and held at the stop | round the arch, down the left orbit lane | the arrow |

So the aimed cell is `2 - notch`, counting cells from 0 at the left; with
notch 3 no cell is aimed and the arrow shows.

- **The aim in a hollow lane** is a ball: rows 2 to 5 of the cell, dots 6 to
  9, `0330 / 3333 / 3333 / 0330`.
- **The aim in the wanted lane** (which is filled) is a dark disc with a
  bright core in the same sixteen dots: `0000 / 0330 / 0330 / 0000`.
- **The arrow**, for the full pull, is dots 0 to 7 of rows 16 to 23, at
  level 3 - it points off the lanes' left end, the way the ball goes round:

      00000000    00 00
      00000000    00 00
      00300000    0C 00
      03000000    30 00
      33333330    FF FC
      03000000    30 00
      00300000    0C 00
      00000000    00 00

  Without the aim at notch 3 those eight dots are dark.

To make the skill shot a player holds the plunger until the ball is in the
filled lane, and lets go. A notch is 286 ms (300 and 280 at 120 and 100
steps a second: 36 and 28 steps, four places of 9 and of 7).

## What changes, and what that costs to draw

| what happens | rows that change | how often |
|---|---|---|
| the page comes up | 11-15 (the words) and 16-23 | once a serve; again if the ball comes back down the lane |
| the blink | 18-22 of ONE cell: rows 16, 17 and 23 of `bright` and `dim` are the same | every `BLINK` steps: six times a second |
| the aim moves | 18-21 of two cells (or of one cell and the arrow's rows 18-22) | at most four times in a pull |
| the page goes down | 11-23 | once, the step the ball is let go |

Nothing is drawn while a ball moves: the page is down the step the plunger
lets go. A whole row of the canvas is sixteen bytes, and a row of the page
is two dark bytes (or the arrow's two), the three cells' four bytes each,
and two dark bytes.

## What the engine needs that it has not got

Read from `apps/flipper/ffdmd.inc` and FLIPPER-SPEC 29; nothing was run on
the engine.

1. **The pictures**: the six cells above (4 bytes x 8 rows each, 192 bytes)
   and the arrow (2 x 8). Or three cells and the two aims laid over rows 2
   to 5, bytes 1 and 2: the aimed pictures differ from their own cells in
   those eight bytes only.
2. **A way to put a row of them on the text layer.** `fd_setrow` takes a
   dot row and its sixteen canvas bytes, which is exactly a row of this
   page; nothing in the module draws a small picture at a byte column, and
   nothing needs to.
3. **The page as a state of the display's words** (`ffe_display`): up by
   the test above; line A is the words `PLUNGE FOR`; line B and the mode's
   clock are not written; rows 16 to 23 are the picture; the signature that
   decides a redraw is (`skill_lane`, `lit`, notch or none).
4. **The clip's end** when the plunger is drawn (rule 1 above).
5. **The objective's words while the ball climbs the lane** are SKILL SHOT /
   BLINKING LANE, where `tools/fftable.py OBJECTIVES` has PLUNGE FOR THE /
   BLINKING LANE.
6. The engine's GET READY / BALL n, a message at the serve, is not shown at
   all by this rule (the clip covers it, then the page takes it down). The
   page keeps the score but has no room for the ball's number.

## Decided here, for the owner to overturn

- **The score stays** on the page; the lanes are 8 dot rows high for it. The
  other way was PLUNGE FOR in the large font where the score is and lanes 15
  rows high.
- **The aim** was not asked for. It is there because the plunger now has
  four notches and the page is where a player can see which one a pull is
  in; it costs eight bytes a move.
- **The launch's clip is cut short** by the plunger, and **messages are
  dropped** while the page is up.
