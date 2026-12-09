# PrintWorks XT — User Guide, Performance Report & Verification Traceability

PrintWorks XT (`PRINTWRK.O88`, native format `.PWX`) is a Print Shop–inspired
desktop publishing application built for **os8088** using the repository's
**8086 C toolchain** (`SPEC.md §73`) and targeting a **4.77 MHz IBM PC/XT**
across **VGA (640×480)**, **EGA (640×350)**, **Hercules (720×348)**, and
**CGA (640×200)** displays, with 640 KB full-featured and 256 KB compact
operation.

Architecture, binary `.PWX` v1 layout, ESC/P & PBM specifications, and
reusable os8088 components are documented in
[docs/PRINTWORKS-SPEC.md](PRINTWORKS-SPEC.md).

---

## 1. Building, Running & Testing

```sh
# 1. Build PRINTWRK.O88 (compiles C, generates art parts, overlays, LZ4 packs)
make printworks

# 2. Build all four floppy distributions (1.44M, 1.2M, 720K, 360K) + 9 sample .PWX files
make printworksdisk

# 3. Run host C99 unit tests under ASan/UBSan + independent ESC/P & PBM oracle
make printworkshost

# 4. Run 4.77 MHz 8088 MartyPC visual/functional QA across VGA, Hercules, CGA, 256K
python3 tools/pw_emu_qa.py --mode all --out docs/printworks/shots

# 5. Run EGA 640x350 MartyPC QA against a private VIDEO=ega build
python3 tools/os88build.py build VIDEO=ega
python3 tools/pw_emu_qa.py --mode ega --boot build/trees/<ega-tree>/os8088-360.img --out docs/printworks/shots
```

### Launching in os8088

Mount any of the four PrintWorks XT floppies (`build/printwrk.img`,
`build/printwrk120.img`, `build/printwrk720.img`, `build/printwrk360.img`) as
drive **B:** (or open `PRINTWRK/` on the live USB/CD volume):

- Double-click **PRINTWRK.O88** to open the **New Project** chooser.
- Double-click any of the 9 bundled `.PWX` files (`BIRTHDAY.PWX`, `BANNER.PWX`,
  `YARDSALE.PWX`, `CALENDAR.PWX`, `LABELS.PWX`, `LETTERHD.PWX`,
  `ENVELOPE.PWX`, `CERT.PWX`, `BAKESALE.PWX`) to launch directly into that
  document via the registered `.PWX` file association.

---

## 2. User Guide & Keyboard Reference

### Supported Project Types (9 types, 18 templates + Blank)

1. **Greeting Cards** — Quarter-fold (4 panels: Front, Inside L, Inside R, Back
   with automatic 180° top-row imposition) or Half-fold (2-sided). Default
   Template 1 is `BIRTHDAY.PWX`.
2. **Banners** — 2 to 6 continuous sheets horizontally with automatic tractor
   paper Form Feed suppression between banner strips.
3. **Signs & Posters** — Full-page Letter/A4 portrait or landscape (`YARDSALE.PWX`).
4. **Monthly Calendars** — Real Gregorian date engine (`pw_geom.c`) handling
   leap years (divisible by 4, century exceptions, 400-year rule) and 5- or
   6-row months (`CALENDAR.PWX`).
5. **Labels & Name Tags** — Repeating grid layouts (e.g. 2×5, 3×10) editing one
   master tile and tiling across the sheet (`LABELS.PWX`).
6. **Letterhead & Stationery** — Header/footer margins and monogram artwork
   (`LETTERHD.PWX`).
7. **Envelopes** — #10 Business (`9.5" × 4.125"`) and A2 Invitation return +
   recipient zones (`ENVELOPE.PWX`).
8. **Certificates & Awards** — Landscape decorative borders, seals and
   signature lines (`CERT.PWX`).
9. **Flyers & Bulletins** — Multi-column headline/body/tear-off layouts
   (`BAKESALE.PWX`).

### Keyboard Reference

| Shortcut | Action |
|---|---|
| `F1` | Open Help overlay |
| `F2` / `Ctrl+S` | Save current `.PWX` document (atomic temp + `.BAK` backup) |
| `F3` | Focus Art browser (VGA/EGA/Hercules) or open Clipart picker (CGA) |
| `F5` | Open Print Preview (side-by-side panels or imposed print sheet) |
| `F9` | Open Print Setup / Print (`Enter` starts print/export) |
| `Ctrl+Z` / `Ctrl+Y` | Undo / Redo (16 slots on 640 KB, 4 slots on 256 KB) |
| `Ctrl+N` / `Ctrl+O` | New Project chooser / Open `.PWX` |
| `Ctrl+X` / `Ctrl+C` / `Ctrl+V` | Cut / Copy / Paste selected object |
| `Ctrl+D` | Duplicate selected object |
| `Arrow keys` | Nudge selected object (with optional grid snap) |
| `Delete` | Delete selected object |
| `Tab` | Cycle selection / modal controls |
| `Enter` | Confirm modal / edit text |
| `Esc` | Dismiss modal or cancel an in-progress print job |

### Card Folding & Printing Guide

- **Quarter-Fold Greeting Cards**: Print **1 sheet** in Print Setup (with
  *Sheet Imposition* enabled, the default for Greeting Cards). Hold the printed
  sheet face-up so **Front** is at the bottom-right:
  1. Fold in half **horizontally** (top half behind bottom half) so Inside Left
     and Inside Right turn upright on the inside.
  2. Fold in half **vertically** (left half behind right half) so **Front**
     faces forward and **Back** ("Made with PrintWorks XT") sits on the back.
- **Continuous Banners**: Load tractor-feed fanfold paper (or spool to
  `PRINT.PRN`), keep *Continuous* enabled, and PrintWorks XT omits intermediate
  Form Feeds (`0x0C`) between sheets so strips join seamlessly.
- **Destinations**:
  - **Epson ESC/P File (`PRINT.PRN`)** — 9-pin Epson ESC/P (`ESC @`, `ESC 3 24`,
    `ESC K` 60 DPI Standard/Draft, `ESC L` 120 DPI High Quality).
  - **LPT1 / LPT2 / LPT3** — Direct Standard Parallel Port (SPP) polling via
    BIOS Data Area (`0040:0008..000C`) with safe non-destructive latch probe
    (preserves control bit 5, never pulses `/INIT` or `/STROBE` during probe),
    paper-out/offline/fault detection, tick timeout, and live `Esc` cancel.
  - **Portable Bitmap (`PRINT.PBM`)** — Standard binary `P4` 1-bit bitmap
    rendered by the exact same sheet rasterizer.

---

## 3. Memory Budget, Package Footprint & 4.77 MHz XT Performance

### Package & Memory Footprint (`build/printwrk.o88`)

| Component | Uncompressed | Compressed (LZ4) | Load Mode |
|---|---:|---:|---|
| Resident code + data (`printwrk.trim.bin`) | 42,800 B | 30,414 B | Eager (DS/CS segment) |
| Resident BSS (`pw_doc`, undo ring, `pw_svec_buf`, `pw_scratch`) | 15,151 B | — | Zeroed in DS segment |
| **Total resident DS+CS claim** | **57,951 B** | — | **7,073 B below 65,024 B cap** |
| Part 0: `PWCORE.BIN` (UI fonts, 18 icons, 16 borders, strings) | 14,529 B | 6,563 B | Eager asset part |
| Part 1: `PRINTWRK.OVL` (77 overlay C functions incl. vector & SVG parser) | 61,141 B | 27,899 B | Overlay segment (`CC_OVL_PART`) |
| Part 2: `PWFONT.BIN` (8 Small ~10px hinted optical fonts — fits 256 KB XT) | ~8 KB | ~6 KB | Lazy LRU part |
| Part 3: `PWVEC.BIN` (ALL 64 clipart items as resolution-independent `PWV1` vectors) | 4,420 B | 4,008 B | Lazy LRU part |
| Part 4: `PWTHUMB.BIN` (64 color + 64 mono 24×20 thumbnails) | 31,236 B | 8,434 B | Lazy LRU part (dropped before print) |
| Part 5: `PWCHOOS.BIN` (9 VGA 112×62 + 9 EGA/Herc 84×44 chooser cards) | 64,624 B | 7,604 B | Lazy (dropped on Chooser exit) |
| Part 6: `PWFONTHD.BIN` (16 Med + Large 24–34 px EPX-smoothed HD fonts) | ~44 KB | ~30 KB | Lazy (skipped on 256 KB XT) |
| **Total `PRINTWRK.O88` package on disk** | — | **~121 KB** | **224 KB free on 360 KB floppy** |

- **C stack discipline (`SPEC.md §73`)**: 157 compiled C functions, **max stack
  frame = 50 bytes** (ceiling: 96 bytes), `stkapps` stack-balance gate passed
  with 0 unbalanced paths.
- **Scalable Vector & SVG Engine (`apps/printwrk/pw_vec.c`)**: All 64 built-in
  clipart items compile into 4,420 B of normalized `PWV1` vector bytecode
  (`PV_RECT`, `PV_ELL`, `PV_LINE`, `PV_POLY`, `PV_PLINE`), rendering at full
  native resolution on VGA, EGA, Hercules, CGA, Print Preview, and 60/120 DPI
  Epson ESC/P + PBM. `File → Import Graphic` also parses standard `.SVG` XML
  files (`viewBox`, `<rect>`, `<circle>`, `<ellipse>`, `<line>`, `<polygon>`,
  `<polyline>`, `<path d="M L H V Q C Z">`, `style`, `#hex` & named colors)
  directly on the 8088 and embeds them in `.PWX` (`SV` chunk). Sample
  `STAR.SVG` and `TROPHY.SVG` ship on every PrintWorks XT floppy.
- **Print band memory**: Bounded single **4 KB temporary claim** (`OSAPI_MEM_CLAIM`)
  + 2 KB sequential I/O buffer, freed immediately on completion or `Esc` cancel.
- **256 KB IBM 5150 XT behavior**: Verified in MartyPC
  (`os8088_5150_cga_gla_256k`). Launches cleanly, drops undo depth from 16 to 4
  slots, and degrades gracefully when conventional RAM cannot hold optional
  32 KB clipart packs simultaneously (border, text, layout and editing continue
  without crashing).

### Measured 4.77 MHz 8088 Timings (MartyPC Cycle-Accurate Emulator)

All timings below are **guest CPU milliseconds** computed directly from MartyPC
8088 clock cycles (`cycles / 4,772.728`), independent of host speed.

| Operation (4.77 MHz 8088) | VGA 640×480 (4bpp) | EGA 640×350 (4bpp) | Notes |
|---|---:|---:|---|
| Launch `PRINTWRK.O88` from 360K floppy B: to Project Chooser | 17.3 s | 16.5 s | Includes LZ4 unpack of resident + `PWCORE.BIN` + `PRINTWRK.OVL` |
| Paint full `BIRTHDAY.PWX` editor (before strip-Y cull) | 51.7 s | — | Baseline before `_pw_glyph` / `_pw_bdr_tile` strip-Y early reject |
| Create `BIRTHDAY.PWX` from the chooser: first editor paint | **36.0 s** | 26.5 s | 35.5 s before `pw_preload_parts()`, which now also brings in `PWFONT.BIN` here rather than under the Print Preview sheet (PRINTWORKS-SPEC 2.1) |
| Nudge object + repaint | 31.1 s | — | Full canvas band redraw on 8088 |
| Open Print Preview (Front + Inside side-by-side) | 29.5 s | — | Renders two panels via shared `pw_render_sheet()` |
| Tick Sheet Imposition (four imposed panels) | 27.6 s | — | |
| Full quarter-fold ESC/P print to `PRINT.PRN` on 360K floppy B: | 128.4 s | 116.0 s | 50,284 B (`ESC K` 60 DPI, 4 imposed panels, 28,766 ink bits) |

The VGA paint, nudge, preview and sheet rows were re-measured on 2026-12-08
(`os8088_xt_vga`, 360K disks, guest cycles from the key press to the UI going
idle; the build before this table's fix gives 35.5 / 31.1 / 29.5 / 28.3 s).
The earlier 43.3 / 40.1 / 36.2 s VGA figures predated the HD-strike and
vector-art work and no longer match the code. The EGA paint figure is PR
#454's 26.5 s; the EGA nudge and preview rows were not re-measured and are
left blank rather than kept from the older build.

---

## 4. Live Emulator Screenshots & Print Verification

All screenshots were captured directly from **MartyPC** (4.77 MHz 8088) and
visually inspected:

| Adapter / Mode | Evidence |
|---|---|
| **VGA 640×480×4bpp** | [vga_chooser.png](shots/vga_chooser.png), [vga_birthday.png](shots/vga_birthday.png), [vga_preview.png](shots/vga_preview.png), [vga_help.png](shots/vga_help.png), [vga_print.png](shots/vga_print.png), [vga_after_print.png](shots/vga_after_print.png) |
| **EGA 640×350×4bpp** | [ega_chooser.png](shots/ega_chooser.png), [ega_birthday.png](shots/ega_birthday.png), [ega_preview.png](shots/ega_preview.png), [ega_after_print.png](shots/ega_after_print.png) |
| **Hercules 720×348×1bpp** | [herc_chooser.png](shots/herc_chooser.png), [herc_birthday.png](shots/herc_birthday.png), [herc_preview.png](shots/herc_preview.png) |
| **CGA 640×200×1bpp** | [cga_chooser.png](shots/cga_chooser.png), [cga_banner.png](shots/cga_banner.png), [cga_art.png](shots/cga_art.png) |
| **256 KB IBM 5150 XT (CGA)** | [xt256k_editor.png](shots/xt256k_editor.png) |
| **Live 8088 Guest ESC/P Output** | [guest_escp_decoded.png](shots/guest_escp_decoded.png) — 50,284-byte `PRINT.PRN` written to FAT12 floppy B: by the 8088 guest, flushed to host, extracted from cluster chain 108, and independently decoded (`resets=2`, `ESC 3 24`, `max_w=507`, **28,766 ink bits** — exact bit-for-bit match with host C99 oracle). |

### Physical Hardware Printer Limitation

> **Hardware note:** Physical paper printing over an IBM PC/XT parallel cable
> to a real Epson FX/LX/MX-80 printer has **not** been tested on hardware yet.
> The hardware LPT1..LPT3 BDA probe, non-destructive latch check, SPP status
> bit checks, timeout, and `Esc` cancel path are implemented and stack-verified
> (`apps/printwrk/pw_lpt.inc`), and the exact ESC/P byte stream produced by the
> 8088 guest has been independently decoded and visually verified in
> [guest_escp_decoded.png](shots/guest_escp_decoded.png).

---

## 5. Story Traceability Matrix (PWX-01 through PWX-20)

| Story | Requirement Summary | Implementation Files | Automated & Visual Verification |
|---|---|---|---|
| **PWX-01** | Architecture, spec, reusable os8088 libs, C toolchain package | [PRINTWORKS-SPEC.md](PRINTWORKS-SPEC.md), [printwrk.asm](../../apps/printwrk/printwrk.asm), [Makefile](../../Makefile) | `make printworks`, `os88test.py fast` (`pkg`, `partoff`, `stkapps`, `livefull`) |
| **PWX-02** | Multi-adapter UI shell (VGA 640×480, EGA 640×350, Herc 720×348, CGA 640×200) | [pw_ui.c](../../apps/printwrk/pw_ui.c), [pw_dlg.c](../../apps/printwrk/pw_dlg.c), [printwrk.c](../../apps/printwrk/printwrk.c) | Inspected MartyPC shots on all 4 adapters (`vga_*`, `ega_*`, `herc_*`, `cga_*`) |
| **PWX-03** | 9 project types + 18 editable templates + Blank + Chooser | [pw_tmpl.c](../../apps/printwrk/pw_tmpl.c), [pw_dlg.c](../../apps/printwrk/pw_dlg.c) | `t_printwrk` (all 18+1 templates round-trip), `vga_chooser.png`, `ega_chooser.png`, `cga_chooser.png` |
| **PWX-04** | Document model, coordinate system, snap/grid, multi-panel/sheet geometry | [pw.h](../../apps/printwrk/pw.h), [pw_doc.c](../../apps/printwrk/pw_doc.c), [pw_geom.c](../../apps/printwrk/pw_geom.c), [pw_native.inc](../../apps/printwrk/pw_native.inc) | `t_printwrk` under ASan/UBSan (`pw_muldiv`, imposition, label grid, calendar dates) |
| **PWX-05** | 8 licensed font families + scaled/styled/rotated text engine | [os88pwart.py](../../tools/os88pwart.py), [pw_draw.inc](../../apps/printwrk/pw_draw.inc), [pw_render.c](../../apps/printwrk/pw_render.c), [LICENSES.txt](../../apps/printwrk/art/LICENSES.txt) | `os88pwart.py selfcheck`, `vga_birthday.png`, `guest_escp_decoded.png` (0° & 180° text) |
| **PWX-06** | 64 clipart pieces (8 categories) with explicit 1bpp mono twins + thumbnail cache | [pw_clipart.py](../../tools/pw_clipart.py), [os88pwart.py](../../tools/os88pwart.py), [pw_draw.inc](../../apps/printwrk/pw_draw.inc) | `os88pwart.py selfcheck`, `herc_birthday.png`, `cga_art.png`, `vga_birthday.png` |
| **PWX-07** | 16 decorative borders + shapes (line, rect, oval) + 8×8 fill patterns | [os88pwart.py](../../tools/os88pwart.py), [pw_draw.inc](../../apps/printwrk/pw_draw.inc), [pw_render.c](../../apps/printwrk/pw_render.c) | `vga_birthday.png` (floral border), `cga_banner.png` (stars border), `t_printwrk` |
| **PWX-08** | Greeting card quarter-fold / half-fold imposition & Print Preview | [pw_geom.c](../../apps/printwrk/pw_geom.c), [pw_render.c](../../apps/printwrk/pw_render.c), [pw_dlg.c](../../apps/printwrk/pw_dlg.c) | `vga_preview.png`, `ega_preview.png`, `herc_preview.png`, `guest_escp_decoded.png` |
| **PWX-09** | Continuous multi-sheet banners (2–6 sheets, FF suppression) | [pw_tmpl.c](../../apps/printwrk/pw_tmpl.c), [pw_print.c](../../apps/printwrk/pw_print.c) | `cga_banner.png`, `pw_escp_decode.py --selfcheck` (`banner.prn`: 3 continuous sheets, 0 mid-FF) |
| **PWX-10** | Real Gregorian calendar generator (leap years, 5/6-row months) | [pw_geom.c](../../apps/printwrk/pw_geom.c), [pw_render.c](../../apps/printwrk/pw_render.c) | `t_printwrk` (Feb 2024/2025/1900/2000, 6-row months), `calendar.pbm` oracle |
| **PWX-11** | Repeating label sheets, envelopes, letterhead, certificates, flyers | [pw_geom.c](../../apps/printwrk/pw_geom.c), [pw_tmpl.c](../../apps/printwrk/pw_tmpl.c), [pw_render.c](../../apps/printwrk/pw_render.c) | `t_printwrk` + `labels.pbm`, `cert2x.prn` (120 DPI × 2 copies) |
| **PWX-12** | `.PWX` v1 binary format (explicit LE, CRC-16, safe temp+backup save, corrupt rejection) | [pw_pwx.c](../../apps/printwrk/pw_pwx.c), [pw_native.inc](../../apps/printwrk/pw_native.inc) | `t_printwrk` (round-trip all 19 docs, bad magic/CRC/version/truncated/required-vs-optional chunks) |
| **PWX-13** | `.PCX`/`.BMP`/`.PIX` graphic import + Collect Project | [pw_native.inc](../../apps/printwrk/pw_native.inc), [pw_draw.inc](../../apps/printwrk/pw_draw.inc), [pw_pwx.c](../../apps/printwrk/pw_pwx.c) | Reuses `apps/os88img.inc`; `pw_imp_blit` unified screen & printer band renderer |
| **PWX-14** | Bounded Undo/Redo (16 slots / 4 on 256 KB), exact dirty flag, Group/Align/Distribute/Z-order | [pw_doc.c](../../apps/printwrk/pw_doc.c) | `t_printwrk` (16-step ring wrap, redo clear on new edit, dirty state, group/align/order) |
| **PWX-15** | Lazy LZ4 part management & 256 KB XT graceful operation | [printwrk.asm](../../apps/printwrk/printwrk.asm), [pw_ui.c](../../apps/printwrk/pw_ui.c) | MartyPC `os8088_5150_cga_gla_256k` (`xt256k_editor.png`), `os88pkg` 54,421 B resident |
| **PWX-16** | Banded 1bpp Epson ESC/P spooler (60/120 DPI, Draft, 4 KB band) + hardware LPT1..3 SPP | [pw_print.c](../../apps/printwrk/pw_print.c), [pw_lpt.inc](../../apps/printwrk/pw_lpt.inc), [pw_draw.inc](../../apps/printwrk/pw_draw.inc) | Live 8088 guest `PRINT.PRN` decoded (`guest_escp_decoded.png`, 28,766 ink bits), `stkapps` clean |
| **PWX-17** | Streaming portable PBM (`P4`) exporter + independent decoder oracle | [pw_print.c](../../apps/printwrk/pw_print.c), [pw_escp_decode.py](../../tools/pw_escp_decode.py) | `make printworkshost` (`birthday.pbm` exact ink match with `birthday.prn`, `labels.pbm`, `calendar.pbm`) |
| **PWX-18** | 4 floppy geometries (1.44M/1.2M/720K/360K) + live USB/CD registration + 9 samples | [Makefile](../../Makefile), [t_image.py](../../tests/unit/t_image.py), [t_diskverify.py](../../tests/unit/t_diskverify.py) | `make printworksdisk`, `os88test.py fast` (`image`, `diskverify`, `livefull`, `pkgzrules`) |
| **PWX-19** | 4.77 MHz XT performance measurement & strip-Y repaint optimization | [pw_draw.inc](../../apps/printwrk/pw_draw.inc), [pw_emu_qa.py](../../tools/pw_emu_qa.py) | Measured MartyPC cycle timings above (strip-Y cull: 51.7 s -> 43.3 s on VGA when introduced) |
| **PWX-20** | Documentation, asset provenance, manual entry & verification report | [PRINTWORKS-SPEC.md](PRINTWORKS-SPEC.md), [PRINTWORKS-GUIDE.md](PRINTWORKS-GUIDE.md), [LICENSES.txt](../../apps/printwrk/art/LICENSES.txt), [PRINTWRK_O88.md](../../tools/guide/manuals/PRINTWRK_O88.md) | `os88test.py fast` (`docindex`, `checkdocs`, `guidelock`) |
