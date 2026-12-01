# Wallpaper

Wallpaper makes a picture of your own into the desktop wallpaper. Give it a
PNG or JPG and it shrinks the picture to a small tile, 64 dots wide, makes a
colour version and a black and white one, and sets the tile as the
wallpaper, repeated across the whole screen. Then it closes.

It shows a small window while it works: the picture's name, a bar that fills
as it goes, and a **Cancel** button.

## Starting Wallpaper

The usual way is the Control Panel's Wallpaper page: when you choose a
picture there, the Control Panel starts Wallpaper with it, and the work
begins at once.

Wallpaper is `WALLIMP.O88`. It lives in the `SYSTEM` folder of the 1.44MB,
1.2MB and 720KB system disks. The 360KB system disk has no room for it, so
on a 360KB machine it is at the top of the utilities disk instead. You can
also double-click it: it then asks for a picture with the standard Open
dialog. If you cancel the dialog, the window stays with an **Open...**
button, so you can choose again.

## Making a wallpaper

While Wallpaper works, the bar fills from left to right. The first part is
reading the file; the rest is the picture being decoded. On an IBM PC/XT a
photo takes about half a minute; a faster machine takes seconds.

When it is done, the desktop shows the new wallpaper and the message
**Wallpaper set** appears at the right of the menu bar. The button changes to
**OK**. The window closes on its own when the message goes, a few seconds
later, or at once when you click **OK** or press **Esc**. The wallpaper is
saved on the system disk, so it is there again the next time os8088 starts.

To stop, click **Cancel** or press **Esc**, or click the window's close box.
Nothing changes: the wallpaper stays as it was.

## How the picture becomes a tile

- The tile is 64 dots wide (a picture narrower than 48 dots makes a tile
  8, 16 or 32 dots wide instead).
- Its height follows the picture's shape, in steps of 8 dots: a 4:3 photo
  makes a tile 64 by 48.
- A tall picture is cut to a square from its middle, 64 by 64.
- Each dot of the tile is the average of the part of the picture under it.
  The colours are the desktop's sixteen, mixed in a fine pattern so that the
  shades in between show.
- The black and white version is for monochrome screens. It has half the
  rows, as every black and white wallpaper does.
- The wallpaper's name is the picture's file name, without the extension.
- A transparent part of a PNG becomes light grey.

## The Wallpaper menu

| Item | What it does |
|---|---|
| About Wallpaper | Shows a small card with the program's name and what it does. Click in the window to put it away |
| Close | Closes the window. A picture still being worked on is dropped and the wallpaper stays as it was |

## Files

Wallpaper reads the picture you give it and changes nothing in that file.
It reads PNG and JPG pictures (baseline and progressive JPEGs, every kind of
PNG), recognised by what is in the file, not by the name.

## Good to know

- A picture larger than 189 KB is refused with **Picture too big**.
- A file that is not a PNG or JPG is refused with **Not a PNG or JPG**.
- A picture the decoder cannot read says **Picture not supported**.
- If memory is short, the message is **Not enough memory**. Close a program
  and try again.
- If the system disk cannot be written (for example, it is write-protected),
  the message is **Can't write system disk** and the wallpaper is not
  changed.
- Every refusal leaves the wallpaper as it was. The window stays, with an
  **OK** button, for as long as the message is up.
