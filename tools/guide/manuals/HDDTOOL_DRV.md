# Hard disk tool

`HDDTOOL.DRV` is everything you see of a hard disk in the Control Panel:
the **Hard Drive** page and the **Format** window that partitions and formats
the disk. It also does the copying when [[INSTALL.O88]] puts os8088 on the
disk so the machine can start from it. It is read off the system disk when
you open that page, and put away when you close the Control Panel.

![The Control Panel's Hard Drive page, showing a 31MB disk.](shot:hddtool-drv-page)

## Reaching it

The hard disk driver, `HDD.DRV`, starts by itself when the machine's BIOS
reports a hard disk. If it did not, open **Control Panel > Drivers** and
tick **Hard Drive**; a blank disk, or an IDE drive the BIOS does not know,
needs this. Then pick **Hard Drive** at the bottom of the Control Panel's
list.

The page lists each disk with its size, and its cylinders, heads and sectors
in the **C**, **H** and **S** boxes. A disk whose shape is unknown says
`Geometry unknown: type it`. Click a box, or move between them with the
Left and Right arrows, and type the number (Backspace takes off a digit),
or step it with `-` and `+`. The line under the boxes says where the
geometry came from: `Set by hand`, `As detected` or `Not detected`. Pick a
disk with the mouse or the Up and Down arrows, then a button:

- **Detect** puts back the geometry the driver found for a disk you set by
  hand, and says `Geometry as detected`. It is grey unless the geometry was
  set by hand.
- **Format** opens the Format window.
- **Install** starts [[INSTALL.O88]], the installer, from the system disk.
- **Mount** gives each usable partition a drive letter and a desktop icon
  (C:, D: and on), the logical drives inside an extended partition
  included. It reads **Unmount** while they are mounted.

## The Format window

![Four partition slots, the first holding a 31MB FAT16 volume.](shot:hddtool-drv-format){right}

A disk has four slots. Each shows its size and what is in it, in the same
words as [[INSTALL.O88]]'s partition list: `FAT16` or `FAT12` for a volume
os8088 can use, after its drive letter when it is mounted (`C: FAT16`);
`Not Formatted` for a FAT slot with nothing in it; `Unpartitioned` for free
space; `Empty, No Room` for a free slot when the disk has no space left to
make another partition; the name of another system's partition, such as `Linux`, or its type
number (`Type 2Bh`); and a reason after a comma when os8088 cannot use it,
such as `Too Big`, `Wrong Geometry` or `Booted From` for the volume the
machine is running from. The bar under the
list is a map of the disk, and the line below it says how much space is
free.

- **Format** makes a usable volume in the selected slot. For a free slot,
  type the size in the **Size** box first. The window asks
  `Erase slot 1? Click Format again`; a second click does it, and the line
  then says `Formatted - now Mount it`.
- **Delete** gives the slot back to free space, after
  `Delete slot 1? Click Delete again`.
- **Close** closes the window.

Each volume can be up to 32MB.

## Installing

**Install** starts [[INSTALL.O88]] from the disk the machine started from.
It walks you through the install a page at a time: the disk, the partition,
whether to keep the files already on it, then the copy. Its own page tells
the whole story. Dedicated Setup media let you choose startup drivers and application
disks. After the system copy, insert each checked disk when Setup asks for it. When you start Setup from USB or CD, the
source drive is marked unavailable in the destination list.

To install from another drive, such as a network drive or a mounted disk
image, open `INSTALL.O88` on that drive instead: it copies from wherever it
was started.

## Why it is a separate file

`HDD.DRV` stays in memory as long as the disk is in use, but the page, its
window and the install's copying are only needed while you are setting the
disk up. Keeping them in
their own file leaves that memory free. If the system disk cannot be read
when you open the page, it says `Need the system disk`.

It is a hidden system file on every system disk. Leave it where it is.
