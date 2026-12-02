# Christmas Tree Decorator - user guide

Choose a room, choose a tree, and decorate the whole place yourself. The game
is a cozy sandbox: no timer, no score, nothing to buy and nothing to download.
There are sixteen rooms and sixteen trees, a toolbox of decorations, a fire
and falling snow, a Holiday Radio, and four places to keep your scenes.

## Starting

Put the game disk in drive B: (or copy it to a hard disk, below) and
double-click `XMASTREE.O88`. The welcome screen offers New Scene, Continue,
Load Scene, Settings, Help and Quit. Continue reopens your last scene.

New Scene walks you through **Choose Your Space** (sixteen rooms on two pages
of eight, each with a picture and a name) and **Choose Your Tree** (sixteen
trees on two pages of eight). Every new scene is bare: the tree stands in its
stand, the walls and mantel are clear, the fire is out, and the snow and the
lights are off.

## Decorating

The toolbox has three tabs: **Tree** (ornaments for the branches), **Room**
(gifts, the cat, a wreath, stockings, candles, rugs and more) and **Lights**
(toppers, garlands, light strings and the lights switch).

1. Pick a decoration from the toolbox.
2. Move over the room. A green frame means it fits where you are pointing; a
   red dotted frame means it does not, and the status line says why.
3. Click to place it. Click again to place another.
4. Click a placed decoration to select it. Drag it to move it, press `Del` to
   remove it, press `C` for its next colour, and `[` and `]` to send it back
   or bring it forward.

Room Effects light the fire (only in a room with a fireplace or a stove) and
make snow fall outside the windows. **Undo** goes back up to 24 steps; **Clear
Room** asks first. **Decorate > Change Tree** and **Change Space** keep what
fits. **Celebrate!** shows your room without the toolbox, and `Esc` brings it
back. A decorated room holds up to 128 decorations.

## Keys

| Key | What it does |
|---|---|
| Tab, Shift+Tab | Next, previous group of controls |
| Arrows | Move inside a group, or move the placement cursor |
| Shift+Arrows | Move 8 pixels at a time |
| Enter | Pick a decoration, or place it |
| Esc | Cancel, close, go back |
| Del | Remove the selected decoration |
| C | Next colour |
| [ and ] | Send back, bring forward |
| Ctrl+Z, Ctrl+Y | Undo, redo |
| Ctrl+S or F2, F3 | Save, open |
| N, P, Space | Next track, previous track, pause |
| M | Music on or off |
| F or Alt+Enter | Full screen on or off |
| F1 | Help |
| Ctrl+Q | Quit |

Everything can be done from the keyboard; a mouse is recommended.

## Music

The Holiday Radio plays instrumental holiday music while you decorate. Open
**Settings** to choose where it plays:

| Setting | What it does |
|---|---|
| Auto | The sound card's FM synthesizer (an AdLib or any Sound Blaster, with the sound driver loaded); the PC speaker if there is no card |
| FM | Always the FM synthesizer |
| Speaker | The one-voice arrangement written for the PC speaker, which every PC has; music starts on by default. On a machine whose sound driver takes over the system's tones, it sounds through the sound card instead of the speaker |
| MIDI | A hardware MIDI port, when the sound driver finds one |
| Off | Silence |

The radio shows the route that is really in use. Music, sound effects, repeat,
shuffle and effect quality are separate switches and are remembered with your
settings, apart from your scenes.

## Saving

Save Scene keeps up to four named scenes in `SYSTEM\APPDATA` on the disk the
game was started from. A save is written to a second copy and read back, so a
failed write keeps your last good scene. If a second copy of the game is open
it can look and edit but not save. If the disk is write-protected, full, or has
no `SYSTEM\APPDATA` folder you can keep working and the game says why the save
did not happen.

## The disks

The whole game does not fit one small floppy, so the rooms and trees live in
pack files (`XM*.XPK`) next to the program. Every disk has a plain-text
`XMDISK.TXT` that names it and lists what it holds.

<!-- xmdisk:table -->
| Floppy | Disk | Files |
|---|---|---|
| 1.44 MB | the whole game on one disk | XMASTREE.O88, HELP.TXT, XMBASE.XPK, XMROOM1.XPK, XMROOM2.XPK, XMMONO.XPK, XMCGA.XPK, XMASCGA.O88 |
| 1.2 MB | the whole game on one disk | XMASTREE.O88, HELP.TXT, XMBASE.XPK, XMROOM1.XPK, XMROOM2.XPK, XMMONO.XPK, XMCGA.XPK, XMASCGA.O88 |
| 720 KB | 1 of 2: Program disk | XMASTREE.O88, HELP.TXT, XMBASE.XPK, XMMONO.XPK, XMASCGA.O88 |
| 720 KB | 2 of 2: Rooms and CGA disk | XMROOM1.XPK, XMROOM2.XPK, XMCGA.XPK |
| 360 KB | 1 of 4: Program disk | XMASTREE.O88, HELP.TXT, XMSTART.XPK, XMASCGA.O88 |
| 360 KB | 2 of 4: Black and white and rooms 2-8 disk | XMMONO.XPK, XMROOM1.XPK |
| 360 KB | 3 of 4: Colour trees and rooms 9-16 disk | XMBASE.XPK, XMROOM2.XPK |
| 360 KB | 4 of 4: CGA colour disk | XMCGA.XPK |
<!-- /xmdisk:table -->

What each pack holds:

| File | What it holds |
|---|---|
| `XMBASE.XPK` | every tree in colour, and the Kyiv room in colour |
| `XMROOM1.XPK` | rooms 2 to 8 in colour |
| `XMROOM2.XPK` | rooms 9 to 16 in colour |
| `XMMONO.XPK` | every room and every tree in black and white |
| `XMCGA.XPK` | every room and tree in four-colour CGA, for `XMASCGA.O88` (which is on the program disk) |
| `XMSTART.XPK` | a starter room and trees, so a 360 KB program disk works alone |

**On a 1.44 MB or 1.2 MB floppy** everything is on the one disk.

**On 720 KB floppies** the Program disk is a complete game: every tree and the
Kyiv room in colour, and every room and tree in black and white. The Rooms and
CGA disk adds the other fifteen colour rooms and the CGA colour set.

**On 360 KB floppies** the Program disk carries a starter room and a few trees
in colour and in black and white. A black-and-white machine (Hercules, or a
CGA screen in its two-colour mode) needs the Program disk and the "Black and
white and rooms 2-8" disk. A colour machine wants the "Colour trees and rooms
9-16" disk (all the colour trees) and the "Black and white and rooms 2-8" disk
(rooms 2 to 8). The "CGA colour" disk holds the
four-colour pictures for the full-screen version, which starts from the
Program disk.

### Changing disks

Start from the Program disk. When you choose a room or tree that is kept on
another disk, the game asks: **Please insert the disk with** followed by the
name of what it needs and its file, for example `Colour rooms 2-8
(XMROOM1.XPK)`. Insert that disk and choose **Retry**, or **Cancel** to carry
on with what you have. Cancelling never loses your scene, and the game never
asks for a disk while you are only decorating. When the game asks for a disk
it names the file, not a disk number, because which disk holds a file depends
on the size of your floppies: match the name to the file list in `XMDISK.TXT`.
Scenes are saved only on the Program disk: the other disks have no
`SYSTEM\APPDATA` folder, so a save can never land on one. If you save while
a content disk is in the drive, the game asks for the Program disk first.

## Colour CGA

`XMASCGA.O88` is a full-screen four-colour CGA version of the same game (light
green, light red and yellow on black), with the toolbox popping up over the
bottom of the screen. Choose **Decorate > Colour CGA Screen**: the game hands
your scene to `XMASCGA.O88` and closes, and the scene, its slot and whether it
has unsaved changes carry over. `XMASCGA.O88` has to be in the same folder or
disk as `XMASTREE.O88`, so it is on every program disk; if it is not there the
game says "The colour CGA screen (XMASCGA.O88) is not here." and nothing changes. `XMASCGA.O88` reads its
pictures from `XMCGA.XPK`. Start either program from the
Program disk, and insert the CGA colour disk when `XMASCGA.O88` asks for it. A
content disk has no save folder.  **Leave** returns to the desktop. A
scene saved in one program opens in the other.

## Installing on a hard disk

Make a folder named `XMASTREE`. Copy every file from every disk of your set
into it with the Disk window (the `XMDISK.TXT` that is on each disk may
overwrite the one before; that is fine). Double-click `XMASTREE.O88` in that
folder: the game looks for its pack files in the folder it was started from
first. Scenes are saved in `\SYSTEM\APPDATA` at the top of the hard disk, not
inside `XMASTREE`. A hard disk with os8088 installed already has that folder.
On any other disk, make a folder `SYSTEM` at the top of the disk and a folder
`APPDATA` inside it; without them you can play but not save.

The Wire installer (`XMASTREE.WPK`) carries the program, its help, the three
colour packs, the black-and-white pack and the starter pack, and can be added to a
disk from The Wire. An installer is limited to 1 MB, so it leaves out the
full-screen colour CGA program (`XMASCGA.O88`) and its pack (`XMCGA.XPK`);
copy those two from the floppy set if you want that screen.

## What it needs

- A PC with 640 KB of memory. Extended memory is not used.
- VGA, EGA, CGA or Hercules graphics. VGA and EGA show colour; CGA and
  Hercules use the black-and-white set in a window.
- A mouse is recommended.
- A sound card is optional; every PC can play the music on its speaker.
- Not for the small 128 KB edition of os8088: the game refuses to start there
  and says so.

## Limits

- The sixteen rooms and trees are fixed; you cannot add your own.
- A scene holds up to 128 decorations and you keep four scenes.
- Undo goes back 24 steps.
- On the smaller floppies a room or tree on another disk costs a disk change.
- Full-screen four-colour CGA is a separate program, `XMASCGA.O88`; it needs `XMCGA.XPK` (see Colour CGA above).
- In a window on a black-and-white CGA screen the room's bottom three rows are hidden; full screen (F) shows the whole room.
- On CGA's black-and-white screen small ornaments show as shapes, not detail: each is a black shape in a white ring, and the snowflake and the bow are hard to tell apart. Hercules shows them clearly, and so does the Colour CGA Screen.
- On black-and-white screens a candle is a small bright mark; there are not the dots to draw its flame.
- The music waits while the disk turns: a floppy read stops the tune and it carries on from the same note afterwards.
- On a PC or XT, if a program will not open after you have changed disks ("Load failed"), choose Refresh in the Disk window and open it again. The desktop has not yet noticed the new disk.
- With a sound driver that takes over the system's tones, the Speaker choice sounds through the sound card.
