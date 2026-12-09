# DOOM

DOOM is id Software's 1993 first-person game, running as a program on the
286-and-later system. It plays in a window on the desktop, beside other
programs, or fills the screen in VGA's 256 colours, and you can switch
between the two at any time without losing your place.

## Starting DOOM

DOOM is in the **DOOM** folder of its hard disk. Double-click **DOOM.O88**,
or double-click a `.WAD` file to play that one. The window shows
`Loading DOOM...` while the engine and the game data are read.

DOOM needs:

- the 286-and-later system, on a 386 or later processor. A 387 maths
  coprocessor is used when there is one and is not needed;
- a little over 3MB of memory free above the first megabyte;
- [[DOOM32.BIN]], the engine, in the same folder as DOOM.O88;
- game data: [[DOOM1.WAD]] (the shareware episode), `DOOM.WAD`, `DOOM2.WAD`
  or `FREEDOOM.WAD`, in the same folder, in `\DOOM` or at the top of drive C.

## Window or full screen

DOOM starts in a 320 by 200 window. On a VGA or VESA screen with 256 colours
it draws in DOOM's own colours; on a 16-colour screen it mixes the nearest
colours in a fine pattern, and on a black-and-white screen it draws in
shades of dots.

Press **Alt+Enter**, or choose **Game > Full Screen**, to fill the screen.
Press **Alt+Enter** again, or **F10**, to come back to the window. Full screen
needs a VGA-compatible card; without one the item is greyed.

## Sound

With [[SOUND.DRV]] loaded and a Sound Blaster in the machine, DOOM plays its
sound effects through the card and its music on the card's FM chip, both at
once:

| Card | Sound effects | Music |
|---|---|---|
| Sound Blaster 16 | 16-bit stereo | FM, in stereo on an OPL3 chip |
| Sound Blaster Pro | 8-bit stereo | FM |
| Sound Blaster, Sound Blaster 2.0 | 8-bit | FM |
| AdLib | none | FM |

Without a sound card DOOM plays silently. If another program is already
playing music on the FM chip, DOOM plays its effects and no music. Set the
volume of each half in DOOM's own menu: **Esc**, **Options**, **Sound
Volume**.

## Playing

| Key | What it does |
|---|---|
| Arrow keys | Move and turn |
| Ctrl | Fire |
| Space | Open doors and use switches |
| Shift | Run |
| `,` and `.` | Step sideways |
| `1` to `7` | Choose a weapon |
| Tab | Map |
| Esc | DOOM's own menu: new game, options, load, save and quit |
| `+` and `-` | Make the view larger or smaller |

In full screen the mouse turns and fires as well.

## The Game menu

| Item | Key | What it does |
|---|---|---|
| Full Screen | Alt+Enter | Fills the screen; Alt+Enter comes back |
| Pause | | Stops the game until you choose it again |
| Quit | | Closes DOOM |

## Good to know

- **"Needs kern_mega + 386+"** means the machine started the real-mode
  system. Start the 286-and-later system instead.
- **"Need 3MB extended RAM"** means there is not enough memory free above the
  first megabyte. Close other programs or add memory.
- **"Needs a newer os8088"** means the system on this disk is older than
  DOOM. Install the current os8088, then start DOOM again.
- **"No DOOM WAD found"** means no game data is in the folder.
- If DOOM stops with a message in its window, it has hit a fault; close the
  window and start it again.
- DOOM's engine is under the GNU General Public License version 2.
