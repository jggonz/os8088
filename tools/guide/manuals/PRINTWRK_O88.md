# PrintWorks XT

PrintWorks XT is a desktop publishing application for greeting cards, banners,
signs, calendars, labels, letterhead, envelopes, certificates and flyers. It
runs on VGA (640x480), EGA (640x350), Hercules (720x348) and CGA (640x200)
screens, prints to Epson ESC/P 9-pin dot-matrix printers or `.PRN` spool files,
and exports portable 1-bit PBM (`P4`) images.

## Starting PrintWorks XT

PrintWorks XT ships on its own floppy disk (`printwrk.img`, `printwrk120.img`,
`printwrk720.img` and `printwrk360.img`) alongside nine sample `.PWX` projects.
Double-click **PRINTWRK.O88** or any `.PWX` document to open it.

The program opens on the **New Project** chooser. Pick one of the nine project
types, choose a paper size (**Letter** or **A4**) and a starting template
(**Template 1**, **Template 2** or **Blank**), and press **Create** (`Enter`).

## Editing a document

- **Tools.** Use the left palette to select and move objects, add text frames,
  insert clipart, draw lines, rectangles or ovals, change fills, or zoom.
- **Right panel / CGA strip.** On VGA, EGA and Hercules the right inspector
  switches between **Art** (64 scalable vector clipart pieces across 8
  categories), **Text** (8 multi-strike optical font families, size, alignment,
  Bold, Italic, Outline, Shadow, 16 colours) and **Page** (16 decorative
  borders, grid snap, margins, orientation and fold mode). On CGA 640x200 a
  compact bottom strip opens the same controls as modal panels.
- **Importing graphics.** **File → Import Graphic** imports scalable `.SVG`
  vector files (embedded inside saved `.PWX` documents) as well as `.PCX`,
  `.BMP` and `.PIX` rasters.
- **Multi-panel projects.** Greeting cards expose **Front**, **Inside L**,
  **Inside R** and **Back** tabs; banners span 2 to 6 continuous sheets;
  calendars generate Gregorian monthly grids with leap-year handling.
- **Undo and saving.** `Ctrl+Z` / `Ctrl+Y` step through up to 16 undo states
  (4 on 256 KB machines). `F2` or `Ctrl+S` saves the `.PWX` document using a
  safe temporary-file and backup-rename sequence with CRC-16 verification.

## Printing and exporting

Press `F5` for **Print Preview** (side-by-side panels or imposed sheet view)
and `F9` for **Print Setup**.

- **Epson ESC/P.** Prints banded 1-bit graphics (`ESC @`, `ESC 3 24`, `ESC K`
  at 60 DPI or `ESC L` at 120 DPI) to **LPT1..LPT3** or a `.PRN` spool file.
  Continuous banners omit intermediate form feeds. Press `Esc` during a job to
  cancel cleanly.
- **PBM export.** Writes a standard binary `P4` bitmap (`.PBM`) rendered by the
  same sheet rasterizer as Print Preview and ESC/P output.

## Keyboard shortcuts

| Key | Action |
|---|---|
| `F1` | Help |
| `F2` / `Ctrl+S` | Save document |
| `F3` | Insert Clipart |
| `F5` | Print Preview |
| `F9` | Print Setup / Print |
| `Ctrl+Z` / `Ctrl+Y` | Undo / Redo |
| `Arrow keys` | Nudge selected object |
| `Delete` | Remove selected object |
| `Esc` | Close modal or cancel print |
