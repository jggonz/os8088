You are designing UI mockups for os8088.com's operating system, os8088: a Macintosh System 1 / early-Windows style GUI operating system for the IBM PC, written in 8086 assembly, that runs on a 4.77 MHz IBM PC/XT. Use your built-in image generation tool. Save every image as a PNG in the current working directory with the exact file names given below. Do not write any other files.

We are adding MUSIC WIRE: an online music store-style app in the spirit of iTunes (2003-2005, the brushed-metal iTunes 4 era), but drawn by this OS. It shows up on the desktop as an icon (a note on a cable, caption "Music") whenever a network card is detected, right beside "The Wire" (the OS's online software library). Music Wire talks to os8088.com, which proxies The Mod Archive (modarchive.org), so the user can SEARCH, BROWSE (charts and genres) and DOWNLOAD ProTracker .MOD music files to a floppy or hard disk, then play them in the OS's Tracker.

Attached are screenshots of the real, running OS:
- `ref-thewire-vga.png`: The Wire, the existing online software library, on VGA 640x480 in black and white. Music Wire must feel like its sibling (same chrome, title bar, menu bar, desktop, 8x8 font).
- `ref-deskcd-vga.png`: Desk CD, a colour (16-colour VGA) app on the same desktop, showing how colour is used inside a window.
- `ref-wirechat-vga.png`: WireChat, a larger network app window with a sidebar, a toolbar row, a list and a status bar.

Hard visual constraints - the mockups must look like something this OS can really draw:
- ONLY the 16-colour EGA/VGA palette: black, blue #0000AA, green #00AA00, cyan #00AAAA, red #AA0000, magenta #AA00AA, brown #AA5500, light grey #AAAAAA, dark grey #555555, light blue #5555FF, light green #55FF55, light cyan #55FFFF, light red #FF5555, light magenta #FF55FF, yellow #FFFF55, white. The CGA and Hercules mockups use ONLY black and white (greys become 50% dither checkerboards). No gradients, no anti-aliasing, no blur, no transparency. "Brushed metal" is suggested with light grey and a sparse dark-grey/white dither, not with a gradient.
- Text is a fixed-width 8x8 pixel bitmap font, bold and blocky exactly like the screenshots. Every glyph is 8 pixels wide. Pixel-crisp.
- Lines are 1 pixel. Buttons, scroll bars, radio buttons and the window frame exactly in the style of the screenshots. Reuse the screenshots' chrome, menu bar ("Music Wire  File  Song"), desktop pattern and icons exactly.
- Render each mockup at the REAL screen resolution, 1:1 pixels.

The window (title "Music Wire", about 560 x 400 on VGA), iTunes-like:
- TOP BAR (light grey "metal" band, ~40 px): on the left three round transport buttons [|<<] [>] [>>|] (Play opens the selected song in Tracker); in the middle the iTunes "LCD" lozenge: a rounded light-yellow/pale panel (use yellow #FFFF55 or white with a black 1px rounded border) showing two centred lines - the song title and "Downloading 37K of 127K" or "Music Wire - 40 songs" - and a thin progress bar under them; on the right a rounded SEARCH field with a magnifier glyph and the typed query "space", and a small [Browse] toggle button.
- LEFT SOURCE LIST (~120 px wide, white or light cyan): a heading "STORE" then rows with 16x16 icons: "Search", "Top Downloads", "Top Rated", "Featured", "New Additions", "Random"; a heading "GENRES" then "Chiptune", "Demo Style", "Electronic", "Trance", "Video Game", "Jazz"...; a heading "LIBRARY" then "Downloaded" (songs saved on this disk). The selected row is highlighted dark blue with white text.
- MAIN SONG LIST: a column header row (light grey) "Name", "File", "Size", "Rating" and rows alternating white / light cyan (iTunes' striped list), each row: song title (e.g. "space_debris", "Elysium", "Space Light", "Spacediver", "Stardust Memories"), the 8.3 file name (e.g. "SPACEDEB.MOD"), the size ("127K"), and a rating as up to five small stars. The selected row is highlighted dark blue with white text. A vertical scroll bar on the right in the OS's style.
- DETAIL STRIP under the list (~64 px): "Elysium" bold, "by Jester - Demo Style - 4 channels - 127K", "Downloaded 112,707 times", and two buttons [Download...] and [Play in Tracker].
- STATUS LINE at the bottom of the window: "40 songs - page 1 of 19   [< Prev] [Next >]".

Mockup files:
1. `muswire-vga-640x480.png` - the full desktop on VGA 640x480 in colour: the Music Wire window open with the search "space" and its results, "Elysium" selected; on the desktop the drive icons and BOTH network icons "Wire" and "Music" in the right column.
2. `muswire-vga-browse-640x480.png` - the same window with "Top Downloads" selected in the source list (no search text), a download in progress in the LCD lozenge ("Downloading 64K of 127K" with the progress bar half full).
3. `muswire-ega-640x350.png` - the same window fitted to EGA 640x350 colour (window about 600 x 300: fewer list rows, the detail strip shortened to two lines).
4. `muswire-cga-640x200.png` - a COMPACT face on CGA 640x200, strictly black and white: the window fills about 620 x 170; no source-list icons, the source list becomes a one-line drop-down "Store: Search" at the top beside the search field; the list shows 8 rows of "Name / Size"; the LCD lozenge is a one-line inverted bar; buttons [Download] [Play] [<] [>].
5. `muswire-herc-720x348.png` - the VGA layout fitted to Hercules 720x348, strictly black and white, dithers instead of colours.
6. `muswire-icon-32.png` - exactly 32x32 pixels: the desktop icon in the exact style of the "Wire" desktop icon in `ref-thewire-vga.png` (1-bit, black outline): a musical note (eighth note) whose stem becomes a network cable with a plug. Background MAGENTA #FF00FF (the transparent key; never use #FF00FF inside the icon). Also `muswire-icon-16.png`, exactly 16x16, the same idea.

Make all the mockups clearly the same app. After saving, verify every file's dimensions, and that every pixel is a palette colour (or #FF00FF in the icons), and fix any that are not.
