# Christmas Tree Decorator

Christmas Tree Decorator is a cozy decorating game. You choose one of sixteen
rooms, from a balcony apartment in Kyiv to a Bosphorus flat in Istanbul, and
one of sixteen trees, then decorate the whole room yourself: ornaments, lights,
garlands and a topper on the tree; stockings, a wreath, candles, gifts, rugs
and a cat around it. Light the fire, let it snow, play the Holiday Radio, and
keep up to four scenes. There is no timer, no score and nothing to buy.

## Starting Christmas Tree Decorator

The program is `XMASTREE.O88`. On the 1.44MB and 1.2MB floppies it is in the
root folder with every room and tree; on the smaller floppies the rooms and
trees are split over several disks, and the program disk is the one that holds
`XMASTREE.O88` (`XMDISK.TXT` on each disk says what it holds). On the live
USB image it is in the `XMASTREE` folder. Double-click it to start.

It needs 640KB of memory and works on a VGA, EGA, CGA or Hercules screen.
Colour screens show the colour rooms; CGA and Hercules windows use the black
and white set. Every PC can play the music on its speaker; a sound card plays
it on its FM synthesizer. You can open more than one copy, but only the first
one saves: the others can look and edit, and say why they cannot save.

## Choosing a room and a tree

New Scene asks for a space and then a tree. Each selector has two pages of
eight with a picture and a name. Click one, then **Use This Space** or **Use
This Tree**, or press `Enter`. **Page** buttons turn the page; **Back** goes
back a step. A new scene is bare: the tree is in its stand, the walls and
mantel are clear, the fire is out, and the snow and lights are off.

## Decorating

The toolbox has three tabs: **Tree**, **Room** and **Lights**. Pick a
decoration, move over the room, and click to place it. A green frame means it
fits where you point; a red dotted frame means it does not. Click a placed
decoration to select it. Drag to move it, `Del` removes it, `C` changes its
colour, and `[` and `]` send it back or bring it forward. A scene holds up to
128 decorations, and Undo goes back up to 24 steps.

Room Effects light the fire, in a room that has a fireplace or a stove, and
make snow fall outside the windows. The Lights tab also holds the tree lights
switch: off, steady or twinkling. **Celebrate!** shows your room without the
toolbox; `Esc` returns.

## The Holiday Radio

The radio plays instrumental holiday music. It has previous, play and pause,
and next buttons and shows the route it is using. **Settings** chooses the
route: Auto (FM on a sound card, otherwise the PC speaker), FM, Speaker, MIDI
or Off, and switches for sound effects, repeat and shuffle.

## The File menu

| Item | Key | What it does |
|---|---|---|
| New Scene... | | Choose a new space and tree |
| Load Scene... | F3 | Open one of your four saved scenes |
| Save Scene... | Ctrl+S, F2 | Name and save the scene |
| Settings... | | Music route, sound effects, repeat, shuffle, quality |
| Quit | Ctrl+Q | Close the program |

## The Decorate menu

| Item | Key | What it does |
|---|---|---|
| Undo | Ctrl+Z | Take back the last change |
| Redo | Ctrl+Y | Put it back |
| Remove | Del | Remove the selected decoration |
| Clear Room... | | Remove every decoration after asking |
| Change Space... | | Move to another room, keeping what fits |
| Change Tree... | | Use another tree, keeping what fits |
| Celebrate! | | Show the room without the toolbox |
| Full Screen | F | Full screen on or off |

## The Music menu

| Item | Key | What it does |
|---|---|---|
| Play/Pause | Space | Start or pause the music |
| Next Track | N | The next tune |
| Previous | P | The previous tune |
| Music On/Off | M | Mute or unmute |

## Files and disks

Scenes and settings are kept in `SYSTEM\APPDATA` on the disk the program was
started from. A save is written to a second copy and read back, so a failed
write keeps your last good scene.

The rooms and trees are in pack files, `XMBASE.XPK`, `XMROOM1.XPK`,
`XMROOM2.XPK` and `XMMONO.XPK`, beside the program. When you choose something
that is on a disk that is not in the drive, the game says **Please insert the
disk with** and names what it needs; insert it and choose **Retry**, or
**Cancel** to keep your scene. To install on a hard disk, copy every file of
every disk of the set into one folder named `XMASTREE`.

## Good to know

- Scenes are saved only on the program disk; the other disks have no save
  folder, and the game asks for the program disk when you save.
- Every action works from the keyboard as well as the mouse.
- It does not run on the small 128KB edition of os8088, and says so.
