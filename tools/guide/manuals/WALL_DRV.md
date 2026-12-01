# Desktop wallpaper

`WALL.DRV` puts a wallpaper on the desktop: a small picture repeated edge to
edge behind every window, in the way of Windows 3.1 and OS/2.

## What is inside it

The drawing of the wallpaper, in two versions. On VGA, EGA and VESA screens
it draws the colour picture. On CGA and Hercules it draws the black and white
picture, which each wallpaper file carries beside the colour one. When a
window moves or closes, only the part of the desktop it uncovered is drawn
again.

The six wallpapers that come with the system are **Bricks**, **Weave**,
**Circuit**, **Floppies**, **Waves** and **Stone**.

## Why you may have it

It is on the system disk. The Control Panel loads it when you choose a
wallpaper and it stays in memory, about 7KB, for as long as a wallpaper is
shown. Choosing **None** frees it, and a machine with no wallpaper does not
carry it. Without the file, or if a wallpaper file is damaged, the desktop
keeps the ground of its theme. The small system disks for 128KB machines do
not have it, so they have no wallpaper.

## Using it

Open the **Control Panel** and choose its **Wallpaper** page. Choose a
picture, or **None** to go back to the theme's own ground: see
[[CTRL.DRV]] and, on a large screen, [[CPWIDE.DRV]]. Close the Control Panel
to keep the choice. At the next start the wallpaper comes back by itself.

## A wallpaper of your own

The wallpapers are the `.WAL` files in the **SYSTEM\WALLPAPR** folder. A
file you copy there appears as a card in the large Control Panel's gallery.
On the compact page the list holds only the six that come with the system.
On the 360KB system disk only **Bricks** and **Weave** are on the disk; the
other four are in the **WALLPAPR** folder of the Utilities disk, and copying
one into the system disk's **SYSTEM\WALLPAPR** folder makes it available.
