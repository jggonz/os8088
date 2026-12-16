# Duke3D Setup

Duke3D Setup installs Duke Nukem 3D (Shareware v1.3D) from four 1.44 MB
floppies into a **DUKE3D** folder on a hard disk. It unpacks the 32-bit engine,
the game data file, and the licence files so [[DUKE3D.O88]] is ready to open
right away.

## Installing from the four disks

Put the first floppy in drive **A:**, open drive **A:**, and double-click
**DUKEINST.O88**. It runs on both the 286-and-later system and the standard
real-mode system, and checks that your chosen hard disk has at least 12 MB
free.

1. Click **Drive** if you have more than one hard disk and want to pick another
   target drive.
2. Click **Install** (or press **Enter**) to begin. Setup copies `DUKE3D.O88`,
   `COPYING`, and `BUILDLIC.TXT`, then unpacks `DUKE3D.P1`.
3. When prompted for disks 2, 3, and 4, swap the requested floppy into the
   source drive and click **Continue** (or press **Enter**). If the wrong disk
   is still in the drive, Setup warns you and waits for the right one.
4. When unpacking finishes, answer **Yes** if you want a **Duke3D** shortcut
   added to your desktop, then click **Close**.

Click **Cancel** or press **Esc** at any time to stop the install and close
the window. An install that is stopped or fails part-way removes
`DUKE3D.O88`, `DUKE32.BIN` and `DUKE3D.GRP` from the **DUKE3D** folder again,
so a half-installed game is never left to start.

## Good to know

- **"Need 12 MB free on disk"** means the target hard disk is too full.
- **"Cluster 32,768 too big"** means the target partition uses 32 KB
  clusters, as a FAT16 partition over 1 GB does. Install to a smaller
  partition.
- **"Wrong disk inserted"** means the drive is empty or holds a disk that is
  not the next one of this same set. Put in the disk Setup asks for.
- **"Bad DUKE3D archive part"** or **"Corrupt archive block"** means a floppy
  could not be read back correctly. Copy that disk again from its image.
- **"DUKE3D is not a folder"** means the target disk has a file named
  `DUKE3D` where the folder would go.
