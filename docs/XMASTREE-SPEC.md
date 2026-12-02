# XMASTREE-SPEC: Christmas Tree Decorator (`apps/xmastree/`, `XMASTREE.O88`)

The binding contract for Christmas Tree Decorator, cited as `XMASTREE-SPEC §N`.
SPEC.md section 140 is its stub. The delivery stories are
[docs/plans/XMASTREE-PLAN.md](plans/XMASTREE-PLAN.md); the build diary is
[HOW-XMASTREE-WAS-BUILT.md](HOW-XMASTREE-WAS-BUILT.md); the acceptance record
is [xmastree/EVIDENCE.md](xmastree/EVIDENCE.md).

A statement here is a contract, not a status report: what is built and what
was seen on the glass is recorded in the plan and the evidence file. Update
this file BEFORE changing an interface it pins.

## 1. Product and shape

A whole-room Christmas decorating sandbox: Welcome -> Choose Your Space (16
rooms) -> Choose Your Tree (16 trees) -> Decorate -> Celebrate / Save. No
timer, score, shop or network. A new scene is BARE: an undecorated tree in its
stand, clear walls, floor and mantel, fire unlit, snow off, lights off.

1.1 **Package.** A C package (SPEC.md 73): one translation unit
`apps/xmastree/xmastree.c` that `#include`s the modules of section 13, shim
`xmastree.asm`, ONE eager `ovl_*` overlay segment carried as a part. Class
byte `OS88_HIGH | OS88_HIGHMEM`. It spends no kernel byte, adds no OSAPI slot,
changes no ABI lock and does not touch `SOUND.DRV`.

1.2 **Kernels.** kern_big and kern_mega run it. kern_small refuses at launch
with a toast in plain words (it has neither the heap nor the window timer).
kern_mega: no arithmetic on any claim segment (`os88_seg_sub` only).

1.3 **Adapters.** VGA, EGA, CGA, Hercules and VESA through one renderer
(section 3, section 7); four-colour CGA full screen is the sibling program of
section 14. Colour is `bpp >= 4`; everything else is the mono path. The layout
is chosen from the display's geometry (section 8.1), never from the adapter's
name and never from how far a window was squeezed.

1.4 **Names.** C symbols `xt_` (`ovl_xt_` in the overlay); renderer asm `xr_`;
audio C `xa_`; pack reader `xp_`; host tools `tools/os88xm*.py`.

## 2. Limits and budgets

| limit | value | why |
|---|---|---|
| resident image + bss | <= 65,024 B (`0xFE00`) | kernel loader |
| overlay segment | <= 65,024 B unpacked | one part |
| UI-task stack | 512 B total; our deepest chain <= 240 B | kernel uses 246 |
| C frame | < 96 B per function; addressable objects `static` | cc8086 gate |
| heap claims per instance | <= 8 (section 2.1) | `MEM_OWNER_MAX` |
| placed items | 128 (`XT_ITEMS_MAX`) | brief US-05 |
| undo history | 24 commands (`XT_UNDO_MAX`) + one whole-scene snapshot | brief US-07 |
| snow particles | 12 / 24 / 40 by quality (pool 40) | brief US-06 |
| twinkle cells per tick | 2 / 4 / 8 by quality | |
| one part / one pack record | <= 65,024 B unpacked chunk; <= 65,024 B packed record | part and segment limits |
| 640 KB XT, VGA, editor open | app-owned heap <= 400 KB | ~515 KB free before launch |

2.1 **Claims (editor, colour).** 1 eager carve (core art, music bank,
overlay); 2 band, 16,384 B, movable; 3 room base (section 4.2); 4 tree sprite; 5
and 6 the decoration banks (lazy parts; colour needs two, mono one); 7 one
transient claim at a time - a thumbnail part while a selector is open, or the
pack scratch during a load (the thumbnail part is dropped first); 8 MIDI pin,
512 B, only while the MIDI route is open. Every claim is movable with a relocation
callback, or carries a `tests/pins.txt` line with its reason. A row for each
goes in `docs/HEAP-CLAIMS.md`.

2.2 **Refusal is a normal path.** A load that cannot get its memory keeps the
current scene and says why; a control that cannot work is greyed with the
fact (no fire in this room, no MIDI port, read-only instance).

2.2.1 **Free-then-load (qa1-01).** A room or tree load first claims beside
the art it replaces and swaps on success. A record refused for memory is
tried once more after the art it REPLACES is freed (the old base for a new
room, the old tree for a new tree; both when both change, never a base the
MIDI route's split already made current). The scene is not touched: it still
names the old room and tree, and a freed one whose name is kept is what
`xp_stale` calls owed, so a load that then fails leaves the old art to be
re-read by the next wake (asking for its disk if it must). Measured on the
640 KB VGA XT: ten New Scenes in a row, none refused, the package's claims
identical on every revisit (`tests/xmrt/xmmem.py`).

## 3. Display model

3.1 **Palette.** The fixed 16 EGA colours on every adapter. Index 13
(`FF55FF`) is the transparency key of SOURCE art and is never drawn. There is
no palette cycling; fire, snow and twinkle are redraws.

3.2 **Room logical space** is **448 x 336** pixels (`XT_ROOM_W`,
`XT_ROOM_H`; 56 bytes a row; 4:3; square pixels on VGA). Every item position,
zone, anchor and mask is in logical coordinates, origin top-left.

3.3 **Row map.** A layout shows the room in `R` display rows: VGA/VESA 336,
EGA 245, Hercules 217, CGA 140 (`336 / pixel aspect`). Display row `d`
(0..R-1) shows logical row `s(d)`:

    t = ((2 * d + 1) * 168) / R            ; integer division: the logical row
                                           ; under the centre of display row d
    s(d) = t            if t and d have the same parity
           t + 1        otherwise (t - 1 when t = 335)

The product exceeds 16 bits (671 * 168): an implementation on the target
steps it incrementally. `R` must be even, or odd and below 253 (for an odd
R of 253 or more the last row would fold back from 335 to 334); the four
values in use qualify, and a layout that would ask for any other odd R takes
R - 1. For a legal R, `s` is strictly increasing and `s(d) == d (mod 2)`, so a 2x2 checker dither
and the mono 2x2 patterns stay intact on every adapter. `xt_rowmap[]` (d ->
s) and `xt_rowinv[]` (logical row -> the first d with s(d) >= row) are built
once per layout. The same map serves room pictures, sprites, thumbnails
(scaled by the same aspect) and hit tests. Columns are never resampled.
`tools/os88xmart.py rowmap` and the C builder must agree bit for bit; the host
test compares them for every R in use.

3.4 **Art exists once per depth**: one colour form (4 planes) and one mono
form (1 plane), both at logical scale. No per-adapter art.

3.5 **Bitmaps.** Bit 7 of a byte is the leftmost pixel. Colour pictures are
plane-major: plane k (bit k of the colour index) at `k * wb * h`, `wb` bytes
a row. This is `OSAPI_GFX_BLITP`'s layout and the band core's.

## 4. Runtime art formats

All multi-byte fields little-endian. `wb` = width in bytes.

4.1 **Sprite record** (`XS`): pre-masked, uniform rows.

    +0  db wb        ; 1..56
    +1  db flags     ; bit0 = 1: mono form
    +2  dw h         ; rows, 1..336
    +4  rows:
        colour: wb mask bytes, then 4 x wb plane bytes (planes 0..3);
                a plane bit is 0 wherever the mask bit is 0
        mono:   wb mask bytes, then wb ink bytes (1 = white), 0 outside mask

Mask bit 1 = opaque. Compose is `dst = (dst AND NOT mask) OR src` per plane,
shifted right by `x AND 7`. A sprite whose `x` is a multiple of 8 takes the
unshifted path (the tree always does).

4.2 **Room base buffer** (one claim): the current room's planes, already
row-decimated to the layout's R rows, plane k at byte offset
`k * 56 * 336` (a fixed 18,816-byte / 1,176-paragraph pitch whatever R is),
followed at offset `XT_BASE_GLASS` = 75,264 (colour) / 18,816 (mono) by the
glass mask (section 4.5), <= 8,192 B, in LOGICAL rows. Claim size 83,456 B colour,
27,008 B mono.

4.3 **Sprite bank** (a lazy part). Sprite indices are global and the same
at both depths. Mono is one bank, `XTDECM.BIN`. Colour does not fit one
65,024-byte part and is two: `XTDECC.BIN` holds the def table, the icons
table and sprites 0 .. `XT_SPR_BANK2` - 1 (tree and lights tabs, effects,
icons); `XTDECR.BIN` holds the sprites from `XT_SPR_BANK2` up (the room tab),
with `ndefs` 0 and a `sprtab` indexed from `XT_SPR_BANK2`. Layout:

    +0  'X','B', db version (1), db ndefs
    +4  dw nsprites
    +6  dw defs_off, dw sprtab_off, dw icons_off
    defs:    ndefs x 16 bytes (section 5.3), sorted by def id
    sprtab:  nsprites x dw offset of a sprite record from the bank start
    icons:   ndefs x dw: the sprite index of the def's palette icon (a
             picture of the item that fits a 48 x 40 cell), or FFFFh when
             the item's own variant-0 sprite fits and is used as it is

4.4 **Pack file** (`XM*.XPK`): raw on disk (never `CZ`-wrapped), records
512-byte aligned.

    sector 0:
    +0  'X','M','P','K'
    +4  db format (1)
    +5  db pack id       ; 1 BASE, 2 ROOMS1, 3 ROOMS2, 4 MONO, 5 CGA (depth 2)
    +6  dw content stamp ; XT_CONTENT_STAMP: must equal the package's
    +8  dw n             ; directory entries, <= 62
    +10 dw fletcher16 of this sector with this field zero
    +12 4 bytes 0
    +16 n x 8:  db kind  ; 1 room, 2 tree
                db id    ; 1..16
                db depth ; 0 colour, 1 mono, 2 four-colour CGA (section 14)
                db 0
                dw first sector
                dw record length in bytes (<= 65,024)
    record:
    +0  dw fletcher16 of the record from +2 to its end
    +2  dw meta length (bytes, stored raw)
    +4  db nchunks (<= 6), db 0
    +6  nchunks x { dw packed length, dw unpacked length }
        meta bytes, then the chunks (each one LZ4 block, `tools/os88lz.py`)

A room record's chunks: colour = planes 0..3 (18,816 B each) + glass mask;
mono = the plane + glass mask. A tree record has one chunk: its sprite record
(section 4.1). The reader checks magic, format, pack id, stamp, the sector checksum,
the directory entry and the record checksum before it uses a byte, and decodes
into the destination only after the whole record has been read and checked;
a failed load leaves the previous room/tree in place (section 11).

4.5 **Room meta** (<= `XT_ROOMMETA_MAX` 1,024 B, copied to a resident static):

    +0  db id, db flags      ; bit0 heat source present, bit1 it is a stove
    +2  db nanchor (1..3), db nshelf (0..6)
    +4  3 x { dw x, dw y }   ; tree anchors: floor point under the trunk
    +16 { dw x, dw y, dw w, dw h }      ; heat opening (0s when none)
    +24 { dw x, dw y, db wb, db 0, dw h } ; glass mask box, x a multiple of 8,
                                          ; wb*h <= 8,192 (h = 0: no glass)
    +32 6 x { dw x1, dw x2, dw y }      ; shelf lines (mantel, sill), top edge
    +68 588 bytes: surface grid, 56 x 42 cells of 8 px, 2 bits a cell,
        row-major, cell 0 in bits 1..0 of byte 0: 0 none, 1 wall, 2 floor

4.6 **Tree meta** (<= `XT_TREEMETA_MAX` 1,280 B, copied to a resident static):

    +0  db id, db flags      ; bit0: small toppers
    +2  dw w, dw h           ; sprite pixels, w a multiple of 8, w <= 240, h <= 272
    +6  dw pivot_x, dw pivot_y  ; the floor point under the trunk, tree-local;
                            ; pivot_y = h - 1
    +10 dw stand_y           ; rows >= stand_y are stand or pot: nothing attaches
    +12 db ntop (1..2), db ndrape (0..5), db nstring (0..4), db 0
    +16 2 x { dw x, dw y }   ; topper anchors (the tip a topper's base sits on)
    +24 db gw, db gh         ; canopy grid, 4-px cells, gw <= 60, gh <= 68
    +26 (gw*gh+7)/8 bytes, row-major, bit 0 of byte 0 first: 1 = foliage
        then ndrape + nstring paths: db npts (<= 40), npts x { db x, db y/2 }

A tree is drawn with its pivot on the room's chosen anchor; its left edge is
rounded to a multiple of 8.

4.7 **Other parts of the .O88.** Core UI art, fonts and text (band-core art
format, IDs 0..255); music and effect banks (IDs 256..511, section 9); thumbnail
parts - `XTTHR1`/`XTTHR2` (rooms 1-8, 9-16), `XTTHT1`/`XTTHT2` (trees), colour,
and `XTTHM` (all 32, mono): opaque pictures, rooms 128 x 96, trees 96 x 96,
each `db wb, db 0, dw h` (the flags byte is 0 at both depths) + planes, with a word-offset directory of 8 or 32
entries at the part start; effect frames (flames in three sizes, snow dot,
light bulb states) live in the decoration bank as ordinary sprites.

4.8 **Sources.** The committed source of every picture and sprite is an
exact-size indexed PNG (16 EGA colours, key 13) under `apps/xmastree/art/`,
with `MANIFEST.json` recording prompt, generator-output hash, crop and
overrides. `make` reads them with a stdlib-only reader; it never opens a
generator, a network socket or Pillow. `XT_CONTENT_STAMP` is the low 16 bits
of SHA-256 over every pack record, packs in id order and records in
directory order. Fletcher-16 everywhere in this file is two sums modulo 255
over the bytes, the result `(sum2 << 8) | sum1`.

## 5. Catalog

5.1 **Rooms** `R01..R16` and 5.2 **trees** `T01..T16`: IDs 1..16, names and
required appearance exactly as the brief's sections 5 and 4 (reproduced in
the plan). Page 1 holds 1..8, page 2 holds 9..16. A room with a heat source:
R02 Lviv (stove), R04 London (fireplace); the art lane may add one where the
architecture has it, as data.

5.3 **Decoration definitions.** IDs are stable for ever; a retired ID is never
reused. The 16-byte def record:

    +0 db id, db category (0 tree, 1 room, 2 lights/toppers)
    +2 db surfaces   ; bit0 WALL 1 SHELF 2 FLOOR 3 FLOORBACK 4 TREE 5 TOPPER 6 DRAPE 7 STRING
    +3 db flags      ; bit0 unique (one per scene), bit1 hangs below a shelf line,
                     ; bit2 snaps to the tree base, bit3 stamped along a path
    +4 db nvar, db nframes       ; colour/style variants; animation frames
    +6 dw spr0                   ; sprite index of variant 0 frame 0;
                                 ; sprite = spr0 + var*nframes + frame
    +8 db w, db h                ; logical pixels (w <= 255: wider art is two defs)
    +10 db pivot_x, db pivot_y   ; the attach point inside the sprite
    +12 db tab, db slot          ; toolbox tab and cell
    +14 dw name text id

| id | name | surfaces | variants |
|---:|---|---|---|
| 1 | Bauble | TREE | 8 colours |
| 2 | Candy cane | TREE | 2 |
| 3 | Gingerbread | TREE | 2 |
| 4 | Snowflake | TREE | 2 |
| 5 | Bow | TREE | 4 |
| 6 | Bell | TREE | 2 |
| 7 | Rocking horse | TREE | 1 |
| 8 | Mini gift | TREE | 4 |
| 9 | Icicle | TREE | 2 |
| 10 | Star topper | TOPPER | 2 (+ small forms) |
| 11 | Angel topper | TOPPER | 1 (+ small) |
| 12 | Bow topper | TOPPER | 2 (+ small) |
| 13 | Tinsel garland | DRAPE | 3 |
| 14 | Bead garland | DRAPE | 3 |
| 15 | Light string | STRING | 4 schemes, 2 frames (dim/lit) |
| 20 | Gift, cube | FLOOR | 6 wraps |
| 21 | Gift, wide | FLOOR | 6 |
| 22 | Gift, tall | FLOOR | 6 |
| 23 | Gift bag | FLOOR | 4 |
| 24 | Cat | FLOOR, unique | 2 coats, 3 idle frames |
| 25 | Wreath | WALL | 2 |
| 26 | Stocking | SHELF (hangs), WALL | 4 |
| 27 | Mantel garland | SHELF (hangs), WALL | 2 |
| 28 | Picture | WALL | 4 |
| 29 | Candles | SHELF, FLOOR | 3, 2 flame frames |
| 30 | Snow globe | SHELF, FLOOR | 2 |
| 31 | Rug | FLOORBACK | 3 |
| 32 | Tree skirt | FLOORBACK, snaps to tree | 3 |
| 33 | Poinsettia | SHELF, FLOOR | 2 |
| 34 | Lantern | SHELF, FLOOR | 2 |
| 35 | Nutcracker | SHELF, FLOOR | 2 |
| 36 | Toy train | FLOOR | 1 |
| 37 | Teddy bear | FLOOR | 1 |
| 38 | Window star | WALL | 2 |

Every room accepts every room item on at least one surface: no decoration
depends on a fireplace.

## 6. Scene model

6.1 **Placed item** (8 bytes, `XT_ITEMS_MAX` 128):

    +0 db def        ; 0 = free slot
    +1 db var
    +2 dw x          ; pivot, room logical; TREE/TOPPER/DRAPE/STRING: tree-local
    +4 dw y
    +6 db attach     ; low nibble surface bit number, high nibble index
                     ; (topper anchor, drape or string number)
    +7 db seq        ; order within its layer, higher is nearer

6.2 **Layers** (draw order): 0 wall, 1 shelf, 2 floor-back, 3 the tree, 4 tree
attachments in the order drape, string, canopy ornaments, topper, 5 floor
items and the cat by `seq`. Front/back commands change `seq` within a layer.

6.3 **Scene state**: room id, tree id, anchor index, effects (fire, snow,
lights 0 off / 1 steady / 2 twinkle), the item array, the 16-byte scene name,
a revision counter and the saved revision (dirty = they differ). Animation
never changes the revision; only commands do, and switching an effect on or
off is a command (it is saved with the scene).

6.4 **Commands** are the only way state changes; each is one undo step and
reports the logical rectangles it dirtied through `xt_dirty()`:
place, move (one step per completed move, however many mouse events), remove,
recolour, order, effect, clear (snapshot-backed), set tree (remap or reset),
set room (transfer or reset). A new command after an undo discards the redo
tail. A preview is not a command and never touches the revision.

6.5 **Placement rules.** `xt_place_test(def, x, y)` answers the snapped
position and validity from the room's surface grid and shelf lines and the
tree's canopy grid, anchors and paths: wall items need a WALL cell under
their pivot; shelf items snap their base to a shelf line within 12 px (or
hang from it); floor items need a FLOOR cell under their base; tree ornaments
need a canopy cell under their hook and lie above `stand_y`; a topper snaps
to a free topper anchor and a garland or light string to the nearest free
path from anywhere over the tree's bounding box; the tree skirt snaps to the tree base; a unique item refuses a second
copy. Tree-attached items are stored tree-local.

6.6 **Changing the tree** offers Remap / Remove tree decorations / Cancel.
Remap scales each tree-local position by the ratio of the canopy boxes and
snaps it to the nearest canopy cell within 16 px; toppers, drapes and strings
re-snap by index; what cannot attach is removed and counted in the prompt.
**Changing the room** offers Keep what fits / Start bare / Cancel: tree items
always transfer; room items are re-tested at their coordinates and removed
when invalid. Cancel leaves everything untouched; nothing ever floats.
The question is asked whenever the tree (or the room) carries at least one
decoration, with the count that would be removed - zero included - so an
explicit reset is always on offer; a bare tree or room asks nothing
(qa1-06). The new tree's or room's meta is read for the counts from the
wake, never from the click, so an insert-disk dialog's Retry repeats it
(qa3-02).

## 7. Rendering

7.1 One renderer composes any rectangle of the room from scene state into the
band and commits it; a full paint is the same code over many strips. Order
for a strip: base copy; snow dots where the glass mask is set; the flame
inside the heat opening; layers 0..5 (section 6.2); editor overlay (selection frame,
placement preview with a valid/invalid outline); commit with
`OSAPI_GFX_BLITP` (colour), BLIT1 (mono) or the band core's BLIT4 fallback.
Nothing reads the glass. Chrome (toolbox, bars, dialogs, selectors) is drawn
by the game kit into the same band.

7.1.1 **An item's look** (qa1-12) is answered by one function, `xt_look`
(xt_pack.c, shared with XMASCGA): which sprite, where and how big an item is
on THIS tree. A topper on a tree whose meta sets bit0 (small toppers) is its
small form, sprite `spr0 + nvar * nframes + var`, at its own record's size,
with its pivot at the same place in it as the big form's (bottom-centre).
Everything else is `spr0 + var * nframes` at the def's size. The renderer,
the hit test, the scene's bounds (so the selection frame and every dirty
rect), the placement preview and XMASCGA's topper and preview all ask it.

7.1.2 **The overlay rect** (qa1-10): the selection frame and the preview
with its outline cover the item's bounds grown by the frame's 2 px. One
helper (`xt_ov_rect`) gives that rect to the draw and to the invalidation.
The rect last invalidated is remembered. When the current one differs,
both the OLD rect and the new one are dirtied (`xt_overlay_sync`). The
current rect can change because the item was dragged, undone, deleted or
re-looked on another tree, or because the selection or the preview changed.
The sync runs on every selection or preview change and at the start of
every slice, so nothing that moves an item needs to know about the frame.

7.2 **Dirty rectangles** are logical, rounded out to 8 px in x, mapped to
display rows by `xt_rowinv`. A command recomposes the union of old and new
bounds only.

7.3 **Bounded work.** A repaint larger than one slice is queued as strips
(<= about one tick of XT work each) and continued from `os88_onwake`; the
music clock is serviced between strips and pending input is not starved.
Nothing draws the whole room from the timer. An unchanged scene with effects
off does no drawing.

7.4 **Effects** run only while the window is visible and unobscured, at the
quality tier's rate (Low: one effect step every 4 ticks; Normal 2; High 1):
snow moves a bounded pool of dots in logical space and recomposes one small
cell per dot; fire steps a 3-frame flame; the cat idles every few seconds;
twinkle toggles a few bulbs. Auto quality is Low on an 8088/8086
(`OSAPI_CPU_INFO`), Normal otherwise.

7.4.0 **A full queue and the snow** (qa1-17).
- **A full queue is never the whole window.** When all `XT_Q_MAX` entries
  are taken, the new rect absorbs the queued entry of its own side whose
  union with it grows least (`ovl_xt_q_absorb`). A chrome union may not
  meet the room. `xt_invalidate_all` is left only for a side with no
  entry at all.
- **One rect per snow step.** A step dirties the bounding box of the dots
  it moved, old and new places, in the room's single glass pane, named in
  display space. The dots are spread over the whole pane, so bands would
  not reduce the area.
- **No step behind its own last.** While the last step's box is still
  queued, the next step waits.
- **Strip culling.** `xr_dots` skips a dot's rows outside the strip before
  `xr_gplot`'s glass-mask multiply. Before this, every small strip ran all
  40 dots through it, and the learned strip shrank to 8 rows.
- **XT measurement, Snow and Fire** (`tests/xmrt/xmfx.py`, 12 s):

  | quality | steps | whole-window repaints | longest still | tick gap |
  |---|---|---|---|---|
  | High | 26 | 0 | 0.5 s | 78 ms |
  | Normal | 29 | 0 | 0.5 s | 71 ms |
  | High, at the old head | 2 | 2 | 7.3 s | 333 ms |

7.4.1 **Input before animation** (qa1-14). Snow, fire, the cat and twinkle
stand still while a dialog or a selector is up (`xt_ui_modal`); the music
plays on. No effects step runs within 2 timer ticks of a key or a click
(`xt_fx_quiet`), and a wake that finds an event already queued steps aside
once and is posted again behind it. A rect inside an open dialog's panel is
neither cut at the room's edges nor composed over the room: the panel fills
its face. A typed character in the Save dialog runs no UI build: the field's
widget key moves by the new text, Save's by its grey at an empty name, and
those are the only rects invalidated (`xu_echo`). XT target: key to echo
<= 150 ms at any effects setting; nine letters at 5 keys/s lose none
(`tests/xmrt/xmtype.py`).

7.4.2 **The click's own strip first** (round 2 (a)). An editor click that
changed the room (a placement, a selection, a preview going off) draws the
room rect it queued as ONE strip, a placed item whole (`XT_ONE_ROWS`), from
inside the click, before the widget rebuild (`xt_flush_room`, in
`xt_ui_click`). The chrome the click changed follows in the click's slice and
the wakes. A selector's or a dialog's click does not flush early: its load
keeps the stack shallow. A mouse-up with nothing to end (no control
drawn pressed, no drag: a placement's release) runs no build and is no
input for the stopwatch (`xt_ui_mouseup` answers 0). A mouse-up that has
something to end restarts the stopwatch only when no input is still
drawing. The click's room strip is not its DONE (`xt_perf_settle` at the
callback's end). XT, at the round-C head: the first item in a scene shows
in 91.8 ms and is drawn in 561 ms; the next item shows in 75.5 ms and is
drawn in 395 ms (`tests/xmrt/xmperf.py` `placement_gift` and
`placement_next`, `xmprof.py --place [--again]`).

7.4.3 **One priority rule, and the music between builds** (round 3).
- **Priority.** The rect that drains first is the first that applies:
  1. An open dialog's panel (`xt_ui_panel`). The panel is clean long before
     the screen beneath has repainted (qa3-11).
  2. The widget the last input acted on (`xt_prior` from `xu_prior`): the
     card under a click, or the focused widget after a key. When that is
     the room (a placement), the status bar's counter and message come
     next, ahead of Undo, Clear Room and the saved field. A placement by
     Enter or Space at the cursor has no early room strip, because the
     preview already shows the item where it lands. Its first visible
     feedback is that status bar: 340-350 ms on the XT, after the widget
     rebuild, recorded as measured (RT-QUEUE 7).
  3. The room.
  The first queued rect that meets it is cut to the part inside, which goes
  to the head; the rest is queued behind.
- **Music between builds.** An input callback gives the music its turn
  before its work and again between its build and its slice. A key the UI
  passes on builds nothing. The wake gives the music its turn first, then
  runs a moved layout's widget build as its own step (`xt_ui_relayout`),
  then the strips, with a turn between each.
- **Long wake slices.** A wake's slice ends for input, not after its 40 ms:
  it stops when a key is in the ROM's type-ahead buffer (0040:001A/001C) or
  a click is in the kernel's queue. Failing that, it runs at most
  `XT_SLICE_RUN` strips past 40 ms under one lock, so the pointer and the
  timer still get their turn.
- **XT measurements.**
  - Longest music-tick gap in a window repaint: 172-186 ms (was 433). That
    is one strip.
  - Window repaint: 5.36 s (was 5.74 at this head, 6.29 at ruling 5).
  - Gaps between slices: 38 x 19 ms, down from 62.
  - Space selector, Right arrow: the new card is drawn first, at 420 ms (its
    own strip). Before, other damage came at 440 ms and the card at 890.
    With ui2's frame-only selection repaint, it is the new card's frame at
    140 ms (FIRST 137 ms).
  - The disk prompt over a repainting selector: its panel is final at
    1.6 s of a 7.0 s repaint. Before, 6.4 s of 6.8 s.
  - Check: `tests/xmrt/xmprio.py`, `xmprof.py --gaps`.

7.5 **Interfaces** the renderer gives the other lanes are in `xt.h` (section 13).

## 8. Interface and flows

8.1 **Layouts** by DISPLAY: its width w and the tallest content box it can
give a window h (the desktop between menu bar and dock, less the title bar):
FULL (w >= 632, h >= 400: room 448x336 left, 184-px toolbox right, action
bar and status below), MID (h >= 240: EGA and Hercules; the same regions with
the row-mapped room), COMPACT (below that: CGA windowed; room and toolbox
only, actions in the toolbox and menus, native fullscreen recommended).
Wider or taller boxes (VESA, more than 64 spare rows) and any fullscreen box
centre the room, at an EVEN row offset (the row map's dither and an
interleaved card's banks keep their parity; CGA 640x200: 30 rows above and
below, qa2-13), and give the spare space to the toolbox; the bands above and
below are painted once, by the full repaint's room-column gaps. The window refuses to shrink below that layout's
minimum (`os88_wm_minsize`, set at creation and whenever the display
changes, qa1-07): the whole room (R rows x 448 px, plus a byte of
alignment), the toolbox at the 184 px its labels are laid out for, and the
layout's bars - FULL at least 400 rows, MID at least 240 - capped at what
the display can give. On VGA that leaves the window barely shrinkable, which
is the point: a squeezed window never clips the room. The exception is CGA
windowed: the tallest content box the desktop gives is 137 rows, 3 short of
R = 140 (R stays 140: the row map is the display's). COMPACT has no bar or
margin to give the rows - the room is its only occupant of that column - so
the window shows the room's top 137 rows and the floor's last 3 rows are
cut; the native fullscreen (Full Screen, or the Colour CGA Screen) shows the
room whole.

8.2 **Screens**: Welcome (New Scene, Continue, Load, Settings, Help, Quit),
Space selector, Tree selector (two pages of eight, thumbnail + name + label,
selected outline and check, page arrows with disabled states, Use/Back),
Editor (tabs Tree / Room / Lights, 3-column palette, colour swatches, room
effects Fire and Snow, the Holiday Radio with a level meter that moves only
with real notes, Undo / Clear / Save / Celebrate), Celebrate (chrome hidden,
same scene, Esc returns), dialogs (Save and Load slots with name entry,
Settings, Help, confirmations, insert-disk, limit reached).

8.3 **Keyboard** reaches everything: Tab moves between regions; arrows move
within a region, move the placement cursor or nudge the selection (Shift = 8
px); Enter activates or places; Esc cancels a preview, closes a dialog, goes
back; Del removes; Ctrl+Z / Ctrl+Y undo and redo; PgUp/PgDn page a selector
or the palette; `[` and `]` send back and bring forward; C cycles colour;
N / P / Space next, previous, pause; M mute; F or Alt+Enter toggles native
fullscreen. Focus never rests on a disabled control. Native menus File,
Decorate, Music, Help mirror the actions; Help > About is the standard card.

8.4 **Mouse**: click a palette cell to pick, move to preview, click to place;
click an item to select, drag to move (polled, one command at release);
controls respond on press with a visible pressed state.

## 9. Audio

9.1 **Routes.** Off, PC speaker, FM (AdLib-compatible OPL2 through the tone
tier / `OSAPI_SND_FM`), hardware MIDI (MPU-401 through `SOUND.DRV`'s
`SNDV_MID*` verbs, GM or MT-32 program map). **Auto** = FM when a sound
driver routes tones to the card (`OSAPI_SND_CAPS` BL = 1 with `SND_CAP_FM`),
else the speaker. MIDI is chosen by hand and greyed when no port answers.
The player shows the route in effect, not the setting.

9.2 **One sequencer**: `apps/cc/gkmus.inc`, extended as shared source (SPEC.md
133) - up to 8 voices, a per-voice route mask, a MIDI backend, pause, a route
override - with defaults under which Byteopoly and Boratype assemble byte for
byte as before. The speaker voice of every track is its own arrangement.
Banks are resident (eager part): no disk during play.

9.3 **Tracks**: at least eight distinct instrumental arrangements, each with
title, credit and licence in `apps/xmastree/music/MANIFEST.json` and on the
credits page. Previous / play-pause / next, repeat and shuffle; music and
effects toggle independently; settings persist apart from scenes (section 10.3).

9.4 **Effects**: pick, place, remove, invalid, save, celebrate. They ride the
tone tier above the music's priority and give the voice back; a track change,
pause, route change and close leave no note sounding and no device held.

9.5 **Clock.** `gkm_tick()` runs from the 18.2 Hz window timer and between
render strips; catch-up after a stall is bounded; an overdue burst is never
flushed to a MIDI port.

9.6 **Disk work pauses the radio, cleanly** (qa3-09). Music on a floppy
cannot keep time across a BIOS transfer, so before an operation's first
disk call (`xt_mus_hold`) every note goes off on every route. That covers a
pack load, a part fetch (thumbnails, the bank) and a scene or settings file.
At the operation's end (`xt_mus_owe`) the timer counts 3 ticks and resumes
it, whether or not the repaint is still draining: a repaint makes no disk
call, and the music plays through it. A hold within those ticks (the next
read of the same operation, such as a room and then its tree) cancels them,
so the reads of one operation sound no blip between them. Separate
operations are separate pauses: a selector's pictures, then the load after
the pick. It resumes where it paused, at tempo: `gkm_pause(0)` restarts the
clock, so nothing is caught up. A screen that touches no disk never pauses
it. That includes paging a selector whose pictures are in memory, tabs and
dialogs. Settings writes SYSTEM.CFG only when a setting changed. XMASCGA
resumes at the operation's end. Check: `tests/xmrt/xmpause.py`.

## 10. Persistence

10.1 **Where.** `SYSTEM/APPDATA/` on the PROGRAM disk - the volume and folder
the package was launched from - through `apps/os88data.inc`. Before any
write, slot read or directory query the package stands in its launch folder
again and confirms its own file is there (the disk in the drive IS the
program disk), then walks root, `SYSTEM`, `APPDATA` afresh: no folder
cluster is ever reused across calls, because the disk may have been changed.
When the program disk is not in the drive the answer is "insert the program
disk", with Retry and Cancel, and the scene stays in memory. A missing or unwritable folder is survived in memory
with a plain message. File operations run on the UI task only, never from
paint; a save is one `OSAPI_FS_OP` progress operation.

10.2 **Scene slots.** Four slots; slot n is the pair `XMAS<n>A.XMS` /
`XMAS<n>B.XMS`. Image:

    +0  'X','M','S','1'
    +4  dw version (1), dw length, dw generation
    +10 db room, db tree, db anchor, db effects (bit0 fire, bit1 snow, bits 2-3 lights)
    +14 16 bytes name (NUL padded), db count, db 0
    +32 count x 8 item records (section 6.1), in slot order
    end dw fletcher16 over everything before it

Load takes the valid image with the newer generation (modulo 65,536) and
validates every field (ids, counts, surfaces, coordinates) into a staging
scene before the live one changes. Save writes the OLDER file, reads it back
and verifies; on failure the previous generation survives and the scene
stays in memory, marked unsaved.

10.3 **Settings** pair `XMASCFGA.DAT` / `XMASCFGB.DAT`, same transaction:
route setting, music on, effects on, repeat, shuffle, last track, quality,
last slot. Never part of a scene.

10.4 **Second instance** is read-only: it can open and edit but every save
is refused with the reason.

## 11. Media

11.1 A pack is looked for by name in the launch folder first (every read
bracketed home with `os88_file_goto_q_mark`), then in the root of every other
removable volume. A pack that is absent, of another build (stamp) or damaged
raises the package's own dialog - "Insert the disk with <label>" - with Retry
and Cancel; Cancel keeps the current scene. The program disk is asked for the
same way when a thumbnail part, the decoration bank or a save needs it. A
memory refusal is not a disk problem and is never shown as one: it is its
own message with one OK, and the scene is unchanged (qa1-02).

11.1.1 **A room and a tree are two loads** (qa2-08). On the 720 KB and 360 KB
sets they can live on different disks, so a change of both (New Scene, a
saved scene) loads each on its own - atomically, with 2.2.1's free-then-load -
and a part that loaded stays loaded: whichever pack is reachable goes first,
the prompt asks for the other, and Retry reads only that one. At most one
prompt per missing disk. For a New Scene the loaded part is the new scene's
at once; Cancel at the second prompt keeps the new scene with that part and
the other one it had ("The tree was not changed." / "The space was not
changed."), and from Welcome, with no other part to keep, returns to the
selector for it. For any other change Cancel puts the art back to what the
scene names (`xt_art_sync`, re-read from the next wake). Measured on the
360 KB set (`tests/xmrt/xmsplit.py`).

11.2 Everything the editor needs for the current scene is in memory before
editing starts: steady editing, effects and music never touch a disk.

11.3 **Distribution.** 1.44 MB and 1.2 MB: one disk. 720 KB and 360 KB: a
program disk that is itself a complete usable scene set, plus content disks,
each labelled by what it holds (the plan lists the files per disk and
the measured free clusters). Only a PROGRAM disk carries `SYSTEM/APPDATA`: a content disk has none, so a
save can never be made on one. The full set delivers all 16 rooms and 16
trees at every depth.

## 12. Lifecycle

Close and every failed launch path release the timer, the audio route, every
claim and the fullscreen latch. Leaving a screen drops the lazy parts only it
used. Focus loss pauses effects (music follows the documented policy: it
keeps playing while the window is merely inactive, pauses when minimised).

## 13. Modules and ownership

| file | lane | holds |
|---|---|---|
| `xmastree.c`, `xmastree.asm`, `xt.h` | lead | the translation unit, the shim, the shared contract header |
| `xt_platform.c` | runtime | callbacks, window, timer, work queue |
| `xt_draw.inc`, `xt_native.inc` | runtime | renderer asm, bridges |
| `xt_render.c`, `xt_layout.c`, `xt_fx.c`, `xt_pack.c` | runtime | compose loop and dirty rects, layouts and row map, effects, pack reader |
| `xt_scene.c`, `xt_undo.c`, `xt_codec.c`, `xt_files.c`, `xt_scene.h` | scene | state, commands, history, save codec and transport |
| `xt_ui*.c`, `xt_ui.h` | UI | screens, toolbox, dialogs, input |
| `xt_audio.c`, `xt_audio.h` | music | player API over gkmus |
| `art/**`, `xt_ids.h` (generated) | art | sources, manifest, generated IDs and tables |

OS-free modules (`xt_scene.c`, `xt_undo.c`, `xt_codec.c`, the row map) build
under `XT_HOST` with target-width typedefs and are tested on the host with
sanitizers against the production source.

## 14. The colour CGA program

14.1 **What it is.** A sibling package, `XMASCGA.O88`
(`apps/xmascga/`). It is built from the windowed app's scene, history,
codec, save, pack and audio sources as SOURCE (`#include`/`%include`, never
a copy).
- Its whole life after the launch checks is one SPEC.md 53 bracket
  (`os88_fsx_run`) in CGA 320 x 200 four-colour (`OS88_FSXM_CGA320`).
- That mode is offered on a CGA, and on EGA and VGA cards.
- Palette 0 at high intensity on black: 1 light green, 2 light red, 3
  yellow.
- It starts from the Disk window, or from XMASTREE's Decorate > Colour CGA
  Screen (14.5).
- It refuses in plain words where the mode is not offered (Hercules: "Needs
  a CGA, EGA or VGA").
- It refuses below 140 KB of free heap, which covers kern_small's machine.
- A refusal made after the window exists stays on screen in that small
  window for four seconds. A toast would die with the instance.
- Leaving returns through FSX, so the kernel restores the desktop, the
  palette and the clock.

14.2 **Same scene, third depth.** A scene saved by either program opens in
the other, and settings are shared (XMASCFGA/B.DAT).

The art's third form is `depth` 2 in pack id 5 (`XMCGA.XPK`) and the bank
`XTDEC4.BIN`. The bank's layout is XTDECM's: one bank, every sprite, the
same def indices.
- **A room record** carries the logical meta (4.5). Chunk 0 is the 320 x 200
  picture, 16,000 B of linear 2bpp rows, bits 7-6 leftmost. The CGA bank
  interleave is applied at commit, not in the file. Chunk 1 is the logical
  glass mask.
- **A tree record** carries the logical meta (4.6). Chunk 0 is a 2bpp
  sprite.
- **A 2bpp sprite** is `db wb, db flags (bit1 set), dw h`, then per row `wb`
  mask bytes and `wb` colour bytes. The mask has both bits set for every
  drawn pixel, and the colour is zero outside the mask.
- **Sprite size.** A logical w x h sprite is `cga_w(w) = (ceil(w*5/7)+3) &
  ~3` pixels wide and `cga_h(h) = round(h*25/42)` rows tall. The reader
  checks both against the meta.
- **Mapping.** A logical point maps to the screen as `x*5/7`, `y*25/42`,
  floored. Item positions stay logical in the scene.

14.3 **Screen.** The room fills the screen.
- **The toolbox** is a strip over the bottom 64 rows: tabs, two rows of
  40x24 cells, a status line. Tab, the right button or the bottom edge shows
  it; picking an item hides it.
- **Panels.** Welcome, the space and tree pickers (paged lists with a
  half-size preview), the save slots with name entry, Settings and Help are
  full-screen panels.
- **Ask boxes** sit over whatever screen raised them.
- **Text** is 40 columns of the kernel's 8x8 face (OSAPI_FONT_GLYPHS,
  copied before the bracket), always opaque.
- **Input** is polled (`os88_fsx_key`, `os88_mouse`). Every action has both
  a key (8.3) and a mouse route.
- **No desktop drawing slot** is called between entering the mode and
  leaving it.
- **The entry procedure is resident**; it calls the eager overlay.
- **The pointer is software.** The mouse and the arrow keys both move it.

14.4 **Composition and clock.**
- **The frame.** Changed rectangles are composed into a 16,000 B frame in
  RAM in the window's draw order. Changed spans are then copied to B800,
  addressing rows through the two banks by additions only.
- **Snow.** Graphics-mode writes do not snow on a CGA, so a commit is not
  tied to retrace. The vertical retrace only paces the idle loop.
- **Slices.** A slice is at most 640 frame bytes, and a row of palette
  cells wider than 40 bytes goes as two four-cell slices. The strip's bands are
  slices of their own, and the room is not composed under the strip.
- **Music.** The music tick is polled from the loop and between a load's
  reads. A load pauses the music (7.3).
- **Effects** use the window's quality tiers. Auto means Low on an 8088.
- **The frame's claim also holds the pack reader's 512-byte band**, at a
  512-byte boundary.

14.5 **Handing the scene over.** Either program can give the live scene to
the other.
1. The giver writes it to `SYSTEM/APPDATA/XMASSWAP.XMS`: the save image
   (10.2), then a four-byte trailer of {slot, 1 = unsaved, the tick it was
   written}.
2. The giver starts the other program BY NAME from the launch folder, using
   `OSAPI_PKG_START`'s plain arm.
3. The giver then closes without asking to save. The scene, its slot and its
   unsaved state go on in the other program.

The receiver looks for the file at launch (`xt_swap_arg`). It takes the file
only while it is fresh (one minute), applies it through `xt_scene_apply`,
and deletes it.

The document arm is not used. It resolves the program through the
association tables, which list only packages that declare an extension.

A missing program is said plainly: "XMASTREE.O88 not found" or "XMASCGA.O88
not found". The shared source is `apps/xmastree/xt_cgaswap.c` and
`apps/xmastree/xt_cgaswap.inc`.

## 15. Verification rows (soak tier; run once in the final pass)

`xmastreehost` (scene/undo/codec/rowmap/manifest), `xmastreefiles` (save
fault injection), `xmastreeart` (manifest coverage, pack and bank decode by a
second reader), `xmastreemus` (bank second decoder, budgets),
`xmastreetarget` (VGA XT tour, installed disk), `xmastreeperf` (placement
feedback, slice length, music service gap), `xmastreestorage` (missing,
corrupt, read-only, full, swap), `xmastreecga`, `xmastreeherc`,
`xmastreeega`, `xmastreevesa`, `xmascga4`, `xmastreefm`, `xmastreespeaker`,
`xmastreemidi`, `xmastreemega286`.
