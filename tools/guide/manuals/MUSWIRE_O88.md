# Music Wire

Music Wire is a music store with two libraries. The Mod Archive, at
modarchive.org, has tracker music: ProTracker modules, the four-channel
`.MOD` files [[TRACKER.O88]] plays. The Mutopia Project, at
mutopiaproject.org, has classical and traditional pieces as MIDI files, the
`.MID` files [[MIDIRACK.O88]] plays. Search and browse both, play songs right
in the window, and download the ones you want to keep to a disk. Everything
travels over the network through os8088.com, so the computer never has to
read a web page.

## Getting Music Wire

Music Wire is not on the os8088 disks. Get it from [[THEWIRE.O88]]: it is
under **Music**. The Wire can run it straight from the network, or save
it to a disk, from where you double-click **MUSWIRE.O88** to start it. When
The Wire saves it, it can also put a shortcut on the desktop.

Music Wire needs an NE1000 or NE2000 network card, the [[ETHER.DRV]] driver
and a working connection to the internet. Without them the window opens
anyway: the display says **No network**, the lists are empty, the buttons
are greyed, and the bottom of the window says:

> Music Wire needs ETHER.DRV and a network card. Control Panel > Drivers
> turns it on.

Music Wire does not run on the small 128KB system, which has no network
support. It plays a module through a Sound Blaster or compatible card with
its sound driver running. If background audio is unavailable, including on
a computer with only an AdLib card, it uses the PC speaker. It plays a MIDI
file on an FM chip, which an AdLib or a Sound Blaster has. Without one it
uses a MIDI port (MPU-401), or the PC speaker with one note at a time.

## The window

Along the top is a bar with three round buttons, a display and a search
field. The display shows what Music Wire is doing: **Connecting...**,
**Asking Music Wire...**, **Loading 34K of 291K** or **Downloading 34K of
291K** with a progress bar, **Saved** and the file name, or an error. While
a song is loaded it shows the song's title, and under it **Playing 1:05 of
3:12**, **Paused** or **Stopped** with the time, with the progress bar
filling as the song plays.

Below it, on the left, is the list of places to look:

| Heading | Rows |
|---|---|
| STORE | Search, Top Downloads, Top Rated, Featured, New Additions, Random |
| MIDI | Search MIDI, All Pieces, Piano, Guitar, Organ, Baroque, Classical, Romantic, Renaissance, Folk, Hymns, Jazz, Modern |
| GENRES | Chiptune, Demo Style, Electronic, Techno, Trance, Ambient, Drum & Bass, Video Game, Soundtrack, Jazz, Funk, Rock, Pop, Classical, Orchestral, Piano, Christmas |
| LIBRARY | Downloaded |

Click a row to fetch that list. The song list on the right shows each song's
name, its file name, its size and its rating as up to five stars. A size or a
rating the archive does not give is left blank.

Click a song to select it. The strip under the list shows its title, artist,
genre, channels, size and how many times it has been downloaded, with
**Download...** and **Play** beside them. For a MIDI file it shows the
composer, the instruments, the licence and who typeset the piece. The bottom line counts
the songs and pages, with **< Prev** and **Next >** to move between pages.
A page holds up to 40 songs.

On a CGA or Hercules screen the window is smaller: a **Store:** chooser
(**MIDI:** in the MIDI library) replaces the list of places, the strip is one line with **Download** and
**Play**, the page arrows are **<** and **>**, and the display is one line:
`> 1:05` and the title while a song plays, `|| 1:05` while it is paused.

## Searching

Click the search field, or start typing while the song list is selected,
then type up to 24 characters and press `Enter`. Music Wire fetches the first
page of matching songs. `Esc` leaves the field. The search looks in the MIDI
library when a row under **MIDI** is selected, and in The Mod Archive
otherwise. A MIDI search looks at titles, composers and instruments.

## Downloading a song

Select a song and click **Download...** (or choose **File > Download...**).
The Save dialog opens with the song's file name filled in. Choose the disk
and folder and click Save. The display counts the download as it arrives,
and says **Saved** with the file name when the song is on the disk. Songs
larger than 64KB download the same way, up to 1MB. Download... only saves
the song. Click **Play** to hear it.

Before you have downloaded anything, the Save dialog opens on the `MEDIA`
folder of the disk Music Wire started from. After that it opens on the
folder you last saved to.

## Playing a song

Click **Play**, press `Enter` in the song list, click the middle round
button, or choose **File > Play**. Music Wire loads the song into memory,
with **Loading** and a progress bar on the display, and plays it as soon as
it has all of it. Nothing is written to a disk. The song plays once, to its
end.

- The middle round button, or the `Space` bar, pauses the song and plays it
  again from where it stopped. While a song is loading, it stops the
  loading.
- The left and right round buttons select the song above or below. While a
  song is loaded, the newly selected song plays.
- Playing another song stops the one playing and lets go of its memory
  first. Playing the same song again starts it from the beginning without
  loading it again.
- Closing Music Wire stops the song and gives all of its memory back.

You can keep browsing while a MIDI file plays, whatever it plays on. Before
it starts, Music Wire works out its length. On an IBM PC or XT that takes a
few seconds for a long piece, and the desktop waits.

With a Sound Blaster you can keep browsing while a module plays. On a slow
computer, a list or a song's details can take a little longer to arrive
while a song plays. Downloading and loading a song use the same connection,
so one waits for the other.

When a module plays on the PC speaker, the display shows **Spk** and the
elapsed time. While it plays, the desktop waits. Press `Space` or click to pause and use
the desktop. Press `Space` in the song list or click the middle button to
resume. Press `Esc` during playback to stop. Let any download finish before
resuming. If you switch windows while a song loads, bring Music Wire back
to the front and press Play. You can play a song without saving it first.

A song that does not fit in free memory says
**Too big for memory**. Download... can still save it, and
Tracker can play it from the disk.

On an IBM PC or XT, Music Wire plays modules at a lower sample rate so the
computer keeps up, and Download... pauses the song before the Save dialog
opens, because the floppy drive and the song cannot share the computer. The
middle round button plays it again from where it stopped.

## Your library

**LIBRARY > Downloaded** lists the `.MOD` and `.MID` files in your library folder: the
folder you last saved a song to, or the `MEDIA` folder before you have saved
any. It works without a network. Select one and click **Play** to hear it.
Music Wire reads the file into memory and plays it, the same as a song from
the store.

## The buttons

| Button | What it does |
|---|---|
| Left round button | Selects the song above, and plays it while a song is loaded |
| Middle round button | Plays the selected song, or pauses and resumes the one playing |
| Right round button | Selects the song below, and plays it while a song is loaded |
| Download... | Saves the selected song to a disk |
| Play | Plays the selected song from the beginning |
| < Prev, Next > | The previous or next page of the list |

## Keys

| Key | What it does |
|---|---|
| Up, Down | The song above or below |
| PgUp, PgDn | A page of the list up or down |
| Home, End | The first or last song |
| `Enter` | In the song list: play the song. In the search field: search |
| `Space` | In the song list: pause or resume the song, or play the selected one |
| `Tab` | Moves between the search field and the song list |
| `Esc` | Stops speaker playback or leaves the search field |
| `Backspace` | Deletes the last character in the search field |

## The menus

| Menu | Item | What it does |
|---|---|---|
| File | Download... | Saves the selected song to a disk |
| File | Play | Plays the selected song |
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
| A song is loading | Wait for the song to load, or stop it with the middle round button |
| No other page | There is no page before or after this one |
| That module is too big | The song is larger than 1MB |
| Not a 4-channel module | The file is not a module Tracker can play. Nothing is saved |
| Not a MIDI file | The file is damaged or is something else |
| MIDI file of an unplayed kind | The file is a format Music Wire does not play |
| Disk full or Folder full | Choose a disk or folder with room and try Download... again |
| Not enough memory | Close something and try again |
| Protected or Write protected | Pick another name or a writable disk |
| Disk error | Check the disk or save to another one |
| PC speaker unavailable | The speaker could not start. Stop any other audio and try again |
| Too big for memory | There is not enough free memory to play the song. Close something, or use Download... |
| The sound card would not play | The sound driver refused the song, usually because another program is using it |
| Could not read (name) | The library file could not be read |
| Music Wire stopped answering | The connection broke during a fetch |
| Music Wire refused the connection | The server would not let Music Wire connect |
| Music Wire did not answer (404) | The server answered with an error; the number is its code |
| Music Wire list not understood | The list arrived but could not be read |
| That song is not the size it said | The download arrived short; try again |

## Files

Music Wire writes only the songs you download. It reads the same optional
file as The Wire, `SYSTEM\APPDATA\WIRE.CFG` on the disk it started from: one
line naming a different server, such as `myserver:8080`. Without the file it
uses os8088.com.

## Good to know

- The modules come from The Mod Archive through os8088.com. Each song keeps
  its composer's terms; the archive's page for a song says what they are.
- The MIDI files are kept at os8088.com. Each is public domain, CC BY or
  CC BY-SA. os8088.com/music/v1/credits lists them all.
- Of The Mod Archive's songs, Music Wire lists only four-channel ProTracker
  modules, because those are the ones Tracker plays.
- File names are shortened to eight letters and `.MOD` or `.MID`.
- Playing leaves your disks untouched. Download... keeps a song on a disk.
