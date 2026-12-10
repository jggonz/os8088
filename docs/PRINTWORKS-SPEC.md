# PrintWorks XT — Architecture, Format, and Verification Specification

**Product:** PrintWorks XT (`apps/printwrk/`, `PRINTWRK.O88`)
**Document extension:** `.PWX`
**Target platform:** os8088 C toolchain (`SPEC.md §73`), Intel 8088/8086 at 4.77 MHz, 640 KB XT full target (256 KB degraded/checked target), VGA 640×480×16, EGA 640×350×16, Hercules 720×348×1, CGA 640×200×1.

---

## 1. Reuse of Existing os8088 Components

PrintWorks XT builds directly on verified os8088 subsystems rather than duplicating them:

| Subsystem | Reused Source | How PrintWorks XT Uses It |
|---|---|---|
| C package & embedded overlay | `apps/cc/Makefile.inc` (`CC_PACKAGE`), `apps/cc/crt0.asm`, `apps/cc/os88.h` | Single translation unit, `CC_HAS_OVL` + `CC_OVL_PART`, `CC_STACK_CLASS OS88_HIGH \| OS88_HIGHMEM`, `CC_HAS_PARTS`, `CC_ONMOVE_PARTS`. |
| Planar / 1bpp strip compositor | `apps/breadxt/draw.inc` (`BX_CORE_ONLY`, `BX_ART2`, `BX_TXID`) | Window-clipped `OSAPI_GFX_BLITP` / `OSAPI_GFX_BLIT1` / `OSAPI_GFX_BLIT4` strip composition over a movable 16 KB band claim (`os88_onmove` updates `bx_bseg`), plus `BX_ART2` off-segment UI string table. |
| 3D bevelled retro chrome | `apps/cc/gk.inc`, `apps/cc/gk.h` | Panels, buttons, tabs, dropdowns, checkboxes, radio buttons, dividers, arrows, colour + 1bpp role tables (`gk_init(bpp)`). |
| Standard alerts & About card | `apps/os88ui.inc` (`OS88UI_ALERT`, `OS88UI_ABOUT`) | Unsaved-changes Save/Discard/Cancel alerts (`os88ui_ask`) and About card (`os88_about_card`). |
| UI bitmap fonts | `apps/win16/fonts/{dlg08,dlg10,dlg13,sys12}.txt` | Packed via `tools/os88bbart.py`'s font format into `PWCORE.BIN`. |
| Document typography (8 families) | `apps/pagedesk/fonts/{serif,sans,mono}-*.t88` + `faces/{archivo,charter}.t88` | Packed into lazy `PWFONT.BIN` with full per-glyph advance widths and bitmaps (SIL OFL 1.1). |
| Raster graphic import | `apps/os88img.inc` + `apps/os88rgb.inc` | Wrapped in `pw_native.inc` to import `.PCX`, `.BMP`, and `.PIX` images onto any page. |
| Overlapping text move | `apps/cword/cwmove.inc` | ES-safe bidirectional `memmove` for multiline text-box editing. |
| Calendar math | `apps/deskcal/dcdate.inc` | Sakamoto weekday + leap-year logic (1980–2099) ported to C, plus `OSAPI_CLK_GET` thunk in `pw_native.inc`. |
| LPT parallel port probing | `drivers/sound/covox.inc` / `drivers/net/lplink.inc` pattern | Safe BDA `0040:0008..000C` 3-word read, latch test preserving control bit 5, SPP status polling with tick timeout and Escape cancel. |

---

## 2. Package & Memory Budget

- **Resident `.o88` ceiling:** `0xFE00` (65,024 bytes image + BSS). Target ≤ 54,000 bytes.
- **Embedded Parts (`CC_PARTS_BEGIN 7`, `apps/printwrk/printwrk.asm`; `PW_PART_*` in `pw.h`):**
  - Part 0 (Eager, LZ4): `PWCORE.BIN` — UI fonts, 18 toolbar/tool icons (4bpp + 1bpp), 16 decorative border tiles (4bpp + 1bpp), indexed UI text records (`BX_TXID`).
  - Part 1 (Eager, LZ4): `CC_OVL_ROW` (`PRINTWRK.OVL`) — `ovl_*` functions: Project Chooser, templates, `.PWX` codec, SVG/`.PCX`/`.BMP` import, Calendar/Label/Envelope/Banner/Page Setup/Properties/Help dialogs, Print Preview, Print Setup, banded ESC/P & PBM exporter.
  - Part 2 (Lazy, LZ4): `PWFONT.BIN` — 8 document font families, small hinted strikes (ASCII 32..126 bitmaps + advance widths).
  - Part 3 (Lazy, LZ4): `PWVEC.BIN` — all 64 clipart items as resolution-independent PWV1 vectors.
  - Part 4 (Lazy, LZ4): `PWTHUMB.BIN` — 64 clipart 24×20 thumbnails, colour + 1bpp mono (`bx_setart2`), so browsing categories never loads the vectors.
  - Part 5 (Lazy, LZ4): `PWCHOOS.BIN` — the 9 high-resolution Project Chooser cards; dropped again when the chooser closes.
  - Part 6 (Lazy, LZ4): `PWFONTHD.BIN` — 8 large 24..34 px display strikes; never fetched on a 256 KB XT (`pw_ed.low_mem`).
- **When a lazy part is fetched.** `pw_preload_parts()` at the top of `os88_paint()`, before a band is opened: `PWFONT` + `PWFONTHD` if the document has a text or calendar object, `PWVEC` if it has clipart, `PWTHUMB` for the art picker or the Art inspector tab. Never from the bottom of a render - see 2.1. The `pw_ensure_*` calls inside the renderer remain as a safety net and cost one compare once the part is in.
- **Heap Claims (all movable via `os88_mem_movable` + `os88_onmove`, pinned around disk I/O):**
  - Display strip band: 16 KB (640 KB XT) or 4 KB (256 KB XT fallback), static 2 KB fallback if claim refused.
  - Undo/Redo ring: `PW_UNDO_SLOTS` (16) × `PW_SNAP_SZ` (2,560 B) = 40 KB on a 640 KB XT; 4 snapshots (10 KB) on a 256 KB XT or when the 40 KB claim is refused.
  - Imported raster store: 16 KB (`PW_MAX_IMPORTS` = 2 slots of 8 KB, freed on New/Close).
  - Printer 1bpp band buffer: 4 KB temporary claim during print/export only (freed immediately on completion or cancel).

### 2.1 Task 0's stack: where a repaint may run

Every PrintWorks callback runs on the UI task's stack - `STK0_SIZE` = **512
bytes** (`kernel/kernel.asm`, SPEC.md 2.1) - and a full repaint is the deepest
thing the package does: `os88_paint` -> `ovl_paint_strip` -> `ovl_paint_preview`
-> `ovl_render_sheet` -> `pw_render_page` -> `pw_render_obj` ->
`pw_render_text_obj` -> `pw_char_adv_seg`. Three rules keep it inside:

1. **An input callback never paints inline.** `pw_repaint()` (key, click, menu
   command, file answer) marks `pw_ed.dirty_paint` and posts `os88_wm_wake`;
   `os88_onwake` takes the lock, arms the clip region and paints from the UI
   task's own event loop, shallower than the click dispatch. Wakes coalesce,
   so keys queued behind one are handled first and the window is painted once.
   If the event ring is full the paint runs where it stands, clipped.
2. **Every paint is clipped.** A callback runs with the lock held and NO clip
   region armed, so an unclipped repaint drew over every window in front of
   PrintWorks, the Standard File dialog it had just opened included.
   `pw_paint_clipped()` arms `os88_wm_clip_set` first and paints nothing when
   none of the content shows; W_PAINT arrives with the kernel's own clip.
3. **No part fetch at the bottom of a render** (section 2's `pw_preload_parts()`). A
   first `os88_part_fetch` is the loader, a floppy read and an LZ4 unpack on
   this same stack.

Measured with `tests/pwdlgstk.py` (deepest byte of task 0 after a 0xCC fill,
`tests/stk0water.py`'s method), MartyPC, BIRTHDAY.PWX, F5 then Sheet
Imposition from a fresh launch:

| build | VGA (`os8088_xt_vga`) | Hercules | CGA |
|---|---:|---:|---:|
| before (inline paint, fetch at render depth) | **510+ of 512**, canary gone: `STACK OVERFLOW` | 450 | — |
| after | 374-378 | 372-390 | 354-392 |

A W_PAINT of the same imposed sheet (another window raised and lowered over
it) measured 400: the kernel's paint dispatch, not PrintWorks', is now the
deepest entry. The row fails above `STK0_SIZE` - 64 (SPEC.md 8.7's interrupt
floor on iron; MartyPC charges 32 of it).

---

## 3. Document Model & Coordinate System

- **Units:** Integer **points** (`1 inch = 72 pt`), signed 16-bit (`int`).
  - Letter: `612 × 792 pt` (8.5 × 11 in)
  - A4: `595 × 842 pt` (8.27 × 11.69 in)
  - Envelope #10: `684 × 297 pt` (9.5 × 4.125 in)
  - Banner: up to `8640 × 612 pt` (up to 10 pages / 120 in), tiled cleanly across sheets or continuous tractor paper.
- **Checked scaling:** All coordinate transforms use `pw_muldiv(a, b, c)` (8086 32-bit `imul`/`idiv` in `pw_native.inc`) with overflow clamping.
- **Display Aspect Ratios (display-only, never stored in document):**
  - VGA 640×480: `1 : 1`
  - EGA 640×350: `35 : 48` (Y scaled by `35/48` relative to X)
  - Hercules 720×348: `29 : 45`
  - CGA 640×200: `5 : 12`
- **Project Types (`PW_PROJ_*`):**
  `0 Greeting Card`, `1 Banner`, `2 Sign`, `3 Calendar`, `4 Labels`, `5 Letterhead`, `6 Envelope`, `7 Certificate`, `8 Flyer`.
- **Pages (`PW_MAX_PAGES = 4`):**
  - Greeting Card: `0 Front`, `1 Inside Left`, `2 Inside Right`, `3 Back` (Half-Fold or Quarter-Fold imposition).
  - Other types: 1..4 pages, or computed banner/poster tile pages.
- **Objects (`PW_MAX_OBJS = 40`):**
  - `PW_OBJ_TEXT` (1): multiline text box (`txt_off`, `txt_len` in the 1,536-byte `PW_TEXT_CAP` text pool), `font` (0..7), `size_pt` (8..96), `style` (`BOLD|ITALIC|OUTLINE|SHADOW|AUTOFIT`), `align` (`L|C|R`), `lead_pct`, `fg` (0..15), `pat` (0..7), `rot` (0..3 × 90°).
  - `PW_OBJ_CLIP` (2): `clip_id` (0..63), `flip` (`H|V`), `rot` (0..3), `fg` tint/remap (`0xFF` = original colors).
  - `PW_OBJ_SHAPE` (3): `sub` (`LINE|RECT|RRECT|ELLIPSE`), `stroke_pt` (0..8), `fg` stroke color, `bg` fill color (`0xFF` = no fill), `pat` (0..7).
  - `PW_OBJ_IMPORT` (4): `imp_slot` (0..3), `flip`, `rot`, `mask_on`.
  - `PW_OBJ_CAL` (5): generated calendar grid bound to document's `cal_year`, `cal_month`, `cal_week_start`, and 31 editable day notes.

---

## 4. `.PWX` File Format Specification (Version 1)

All multi-byte fields are **explicitly serialized little-endian** (never raw C struct dumps).

### Header (32 bytes)
| Offset | Size | Field | Description |
|---:|---:|---|---|
| 0 | 4 | `magic` | `"PWX1"` (`50 57 58 31`) |
| 4 | 2 | `version` | `1` (unsupported versions > 1 rejected cleanly) |
| 6 | 2 | `flags` | bit 0: has embedded imports, bit 1: has calendar notes |
| 8 | 2 | `checksum` | CRC-16/CCITT of all bytes following the 32-byte header |
| 10 | 2 | `total_lo` | Total payload bytes (low 16) |
| 12 | 2 | `total_hi` | Total payload bytes (high 16) |
| 14 | 1 | `proj_type` | `0..8` (`PW_PROJ_*`) |
| 15 | 1 | `paper_kind` | `0` Letter, `1` A4, `2` Env #10, `3` Custom |
| 16 | 2 | `page_w` | Page width in pt (`72..1440`) |
| 18 | 2 | `page_h` | Page height in pt (`72..1440`) |
| 20 | 2 | `margin_x` | Horizontal print margin in pt |
| 22 | 2 | `margin_y` | Vertical print margin in pt |
| 24 | 1 | `orient` | `0` Portrait, `1` Landscape |
| 25 | 1 | `fold_mode` | `0` None, `1` Half-Fold, `2` Quarter-Fold |
| 26 | 1 | `num_pages` | `1..4` |
| 27 | 1 | `num_objs` | `0..40` (`PW_MAX_OBJS`; more is refused) |
| 28 | 4 | `reserved` | `0` |

### Tagged Chunk Stream (follows Header)
Each chunk has a 6-byte header: `char tag[2]`, `u16 flags` (bit 0 = required), `u16 len`.
Unknown chunks with `flags & 1 == 0` are skipped safely; unknown chunks with `flags & 1 != 0` return `PW_ERR_UNSUP`.
- **`PG`** (required): Per-page setup (`border_id`, `border_color`, `border_w_pt`, `bg_color`, `tile_cols`, `tile_rows`, `overlap_pt`, `banner_pages`, `banner_cont`, `lbl_rows`, `lbl_cols`, `lbl_w`, `lbl_h`, `lbl_gx`, `lbl_gy`, `lbl_start`, `lbl_repeat`, `env_feed`).
- **`OB`** (required): Fixed 32-byte serialized object records (`num_objs` records).
- **`TX`** (required): Text pool bytes (`u16 used`, followed by `used` UTF-7/ASCII bytes).
- **`CA`** (optional): Calendar state (`year`, `month`, `week_start`, `u16 note_lens[31]`, followed by day note strings).
- **`IM`** (optional, one per embedded import): `u8 slot`, `u8 flags`, `u16 w`, `u16 h`, packed 4bpp raster data (`((w+1)/2)*h` bytes) + optional 1bpp mask (`((w+7)/8)*h` bytes).

### Safe Save Sequence
1. Validate free disk space (`os88_disk_free_kb`) before writing.
2. Serialize to temporary file `PWXSAVE.TMP` in the target folder.
3. Verify byte count written matches expected payload.
4. If target file already exists, rename existing file to `PWXBACK.BAK` (deleting any stale `PWXBACK.BAK`), rename `PWXSAVE.TMP` to target name, then delete `PWXBACK.BAK`.
5. On any failure (disk full, write-protected, I/O error), leave the previous good file intact and report the exact `os88_ferr_text` reason.

---

## 5. Printer Engine: Epson ESC/P & PBM Export

- **Banded 1bpp Rasterizer:** Allocates a single 4 KB 1bpp band buffer (e.g. `480 px wide × 64 rows` or `960 px wide × 32 rows` at 60/120 DPI) and runs the **exact same layout/object renderer** used by screen & Print Preview, passing a 1bpp printer device adapter.
- **Imposition:**
  - Greeting Card Half-Fold: Front (right half) + Back (left half) on Sheet 1; Inside Left + Inside Right on Sheet 2 (with manual reverse-side prompt/guidance).
  - Greeting Card Quarter-Fold: Single sheet — Front bottom-right, Back bottom-left, Inside Left top-left (180° rotated), Inside Right top-right (180° rotated).
  - Banner: Sequential landscape/portrait strips across N pages (continuous tractor feed omits `FF` between strips; cut-sheet emits `FF` + optional alignment ticks).
  - Poster/Sign Tiling: `tile_cols × tile_rows` sheets with configurable overlap and corner registration marks.
  - Labels: `rows × cols` grid honoring `start_pos` (skipping already-used labels on partly used sheets).
- **ESC/P Graphics Subset (Epson FX/LX 9-pin compatible):**
  - Init: `ESC @` (`1B 40`), set line spacing `ESC 3 24` (`1B 33 18` = 24/216" = 8/72" = 8 vertical pins at 72 DPI).
  - Per 8-pixel band: `ESC K nL nH <data>` (60 DPI standard) or `ESC L nL nH <data>` (120 DPI high quality), column-major vertical 8-bit bytes (MSB = top pin), followed by `CR LF` (`0D 0A`).
  - Draft mode: 60 DPI single-density fast pass (`ESC K`) with optional sparse dithering (clearly noted in Print Setup; never silently omits graphics).
  - Page end: `FF` (`0C`) for cut sheets, omitted between continuous banner strips; final `ESC @` reset.
- **PBM Export (`P4` raw binary monochrome):**
  - Streams `P4\n<W> <H>\n` followed by row-major MSB-first 1bpp raster bands (`1` = black ink, `0` = white paper) directly via `os88_file_write_seq`.
- **Hardware Transport (`LPT1`–`LPT3`):**
  - Reads BDA `0040:0008..000C` (3 words only), probes port safely without pulsing `/INIT` or `/STROBE`, checks status (`PE`, `OFFLINE`, `/ERROR`, `/BUSY`) before each byte with tick-bounded timeout and live Escape cancellation.

---

## 6. Specialist Ownership & Acceptance Traceability (PWX-01 .. PWX-20)

| Lane / Module | Files | Stories Owned |
|---|---|---|
| Platform & Display (A) | `printwrk.asm`, `pw_native.inc`, `pw_draw.inc`, `pw_plat.c` | PWX-02, PWX-03, PWX-18 |
| Document & Persistence (B) | `pw_doc.c`, `pw_pwx.c`, `pw_undo.c`, `pw_imp.c` | PWX-04, PWX-14, PWX-15, PWX-19 |
| Typography & Layout (C) | `pw_geom.c`, `pw_render.c`, `pw_cal.c` | PWX-05, PWX-07, PWX-08, PWX-09, PWX-10, PWX-11, PWX-13 |
| Editor & Workflows (D) | `pw_ui.c`, `pw_dlg.c`, `pw_tmpl.c`, `pw_help.c` | PWX-01, PWX-02, PWX-03, PWX-12, PWX-20 |
| Printing & Export (E) | `pw_print.c`, `pw_lpt.inc`, `tools/pw_escp_decode.py` | PWX-08, PWX-09, PWX-11, PWX-16, PWX-17 |
| Assets & Verification (F) | `tools/os88pwart.py`, `apps/printwrk/art/*`, `apps/printwrk/hosttest/*`, `tests/unit/t_printwrk.py` | PWX-05, PWX-06, PWX-07, PWX-18, PWX-20 |
