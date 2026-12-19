# Music Wire

Music Wire is a music store for The Mod Archive, the large online library of
tracker music at modarchive.org. Search it, browse its charts and genres,
play songs in [[TRACKER.O88]] straight from memory, and download the ones
you want to keep to a disk.
Music Wire lists ProTracker modules, the four-channel `.MOD` files Tracker
plays. Everything travels over the network through os8088.com, so the
computer never has to read a web page.

## Starting Music Wire

Music Wire is in the `SYSTEM` folder of the 720KB, 1.2MB and 1.44MB system
disks and the live media, and at the root of the 360KB network disk.

- When the network driver is running and Music Wire is in the boot disk's
  `SYSTEM` folder, a **Music Wire** icon appears on the desktop beside
  **Wire**. Double-click it. The icon goes away when the driver is turned
  off.
- Or open the folder that holds it and double-click **MUSWIRE.O88**.

Music Wire needs an NE1000 or NE2000 network card, the [[ETHER.DRV]] driver
and a working connection to the internet. Without them the window opens
anyway: the display says **No network**, the lists are empty, the buttons
are greyed, and the bottom of the window says:

> Music Wire needs ETHER.DRV and a network card. Control Panel > Drivers
> turns it on.

Music Wire does not run on the small 128KB system, which has no network
support.

## The window

Along the top is a bar with three round buttons, a display and a search
field. The display shows what Music Wire is doing: **Connecting...**,
**Asking Music Wire...**, **Loading 34K of 291K** or **Downloading 34K of
291K** with a progress bar, **Opening** or **Saved** and the file name, or an
error.

Below it, on the left, is the list of places to look:

| Heading | Rows |
|---|---|
| STORE | Search, Top Downloads, Top Rated, Featured, New Additions, Random |
| GENRES | Chiptune, Demo Style, Electronic, Techno, Trance, Ambient, Drum & Bass, Video Game, Soundtrack, Jazz, Funk, Rock, Pop, Classical, Orchestral, Piano, Christmas |
| LIBRARY | Downloaded |

Click a row to fetch that list. The song list on the right shows each song's
name, its file name, its size and its rating as up to five stars. A size or a
rating the archive does not give is left blank.

Click a song to select it. The strip under the list shows its title, artist,
genre, channels, size and how many times it has been downloaded, with
**Download...** and **Play in Tracker** beside them. The bottom line counts
the songs and pages, with **< Prev** and **Next >** to move between pages.
A page holds up to 40 songs.

On a CGA screen the window is smaller: a **Store:** chooser replaces the list
of places, the strip is one line with **Download** and **Play**, and the page
arrows are **<** and **>**.

## Searching

Click the search field, or start typing while the song list is selected,
then type up to 24 characters and press `Enter`. Music Wire fetches the first
page of matching songs. `Esc` leaves the field.

## Downloading a song

Select a song and click **Download...** (or choose **File > Download...**).
The Save dialog opens with the song's file name filled in. Choose the disk
and folder and click Save. The display counts the download as it arrives,
and says **Saved** with the file name when the song is on the disk. Songs
larger than 64KB download the same way, up to 1MB. Download... only saves
the song. Click **Play in Tracker** to hear it.

Before you have downloaded anything, the Save dialog opens on the `MEDIA`
folder of the disk Music Wire started from. After that it opens on the
folder you last saved to.

## Playing a song

Click **Play in Tracker**, press `Enter` in the song list, click the middle
round button, or choose **File > Play**.

A song you saved with Download... opens from its disk. Any other song plays
from memory. Music Wire loads the song into a RAM disk, with a progress bar
and **Loading** on the display, and opens it in Tracker from there. Nothing
is written to a floppy or a hard disk. Music Wire starts the Ram Disk
driver, [[RAMDISK.DRV]], if it is off, and the RAM disk's icon appears on
the desktop while the song is in it.

Music Wire keeps one song in memory at a time. Playing another song
replaces it, and playing the same song again opens it without loading it
again. When you close Music Wire it deletes its song from the RAM disk, and
gives the memory back if it set up the RAM disk itself and nothing else is
on it. Files you put on the RAM disk stay there. Tracker keeps playing the
song it has already read.
The Ram Disk driver itself stays on until you turn it off on the Drivers
page or restart.

On a computer without extended memory the song sits in memory twice, once
on the RAM disk and once in Tracker, so a large song may not fit. Download...
saves it to a disk instead, and Tracker plays it from there.

Tracker must be on a disk in a drive. It is on the apps disks, and on a hard
disk after an install. Without it, the system says why it could not open
the song.

## Your library

**LIBRARY > Downloaded** lists the `.MOD` files in your library folder: the
folder you last saved a song to, or the `MEDIA` folder before you have saved
any. It works without a network. Select one and click **Play in Tracker** to
hear it.

## The buttons

| Button | What it does |
|---|---|
| Left round button | Selects the song above |
| Middle round button | Plays the selected song |
| Right round button | Selects the song below |
| Download... | Saves the selected song to a disk |
| Play in Tracker | Plays the selected song, from memory unless you saved it |
| < Prev, Next > | The previous or next page of the list |

## Keys

| Key | What it does |
|---|---|
| Up, Down | The song above or below |
| PgUp, PgDn | A page of the list up or down |
| Home, End | The first or last song |
| `Enter` | In the song list: play the song. In the search field: search |
| `Tab` | Moves between the search field and the song list |
| `Esc` | Leaves the search field |
| `Backspace` | Deletes the last character in the search field |

## The menus

| Menu | Item | What it does |
|---|---|---|
| File | Download... | Saves the selected song to a disk |
| File | Play | Plays the selected song in Tracker |
| File | Close | Closes Music Wire |
| Song | Previous Page | Fetches the previous page of the list |
| Song | Next Page | Fetches the next page of the list |

The **Music Wire** menu at the left of the bar has **About Music Wire** and
**Close**.

## Messages

| Message | Means |
|---|---|
| Select a song first | Nothing is selected |
| Song details loading | Wait a moment for the song's details |
| A download is running | Wait for the current download to finish |
| No other page | There is no page before or after this one |
| That module is too big | The song is larger than 1MB |
| Not a 4-channel module | The file is not a module Tracker can play. Nothing is saved |
| Not enough disk space | Choose another disk |
| Not enough memory | Close something and try again |
| Could not write (name) | The disk refused the file |
| Needs RAMDISK.DRV | Playing from memory needs the Ram Disk driver on the system disk. Download... saves the song instead |
| RAM disk is full | The RAM disk has no room for the song. Delete files from it, or use Download... |
| Too big for memory | There is not enough memory to play the song from memory. Close something, or use Download... |
| Nothing opens .MOD files | Tracker is not on any disk in a drive |
| Music Wire stopped answering | The connection broke during a fetch |
| Music Wire refused the connection | The server would not let Music Wire connect |
| Music Wire did not answer (404) | The server answered with an error; the number is its code |
| Music Wire list not understood | The list arrived but could not be read |
| That song is not the size it said | The download arrived short; try again |

## Files

Music Wire writes only the songs you download, and the song it plays from
memory, which goes on the RAM disk and is deleted again. It reads the same optional
file as The Wire, `SYSTEM\APPDATA\WIRE.CFG` on the disk it started from: one
line naming a different server, such as `myserver:8080`. Without the file it
uses os8088.com.

## Good to know

- The songs come from The Mod Archive through os8088.com. Each song keeps
  its composer's terms; the archive's page for a song says what they are.
- Music Wire lists only four-channel ProTracker modules, because those are
  the ones Tracker plays.
- File names are the archive's, shortened to eight letters and `.MOD`.
- Playing from memory leaves your disks untouched. Download... keeps a
  song on a disk.
- Tracker's play list can name a song Music Wire played from memory. After
  Music Wire deletes it, that entry reports the file missing.
- On a computer with extended memory, set the RAM disk to use it in
  Control Panel > Drivers > Ram Disk. The song then costs no conventional
  memory.
