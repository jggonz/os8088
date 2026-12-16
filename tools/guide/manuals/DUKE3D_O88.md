# Duke Nukem 3D

Duke Nukem 3D is 3D Realms' 1996 Build-engine first-person game, running on the
286-and-later system. It plays inside a 320 by 200 window on the desktop beside
other programs, or fills the screen in VGA's 256 colours, and switches between
the two at any time without losing your place.

## Starting Duke Nukem 3D

Duke Nukem 3D lives in the **DUKE3D** folder of a hard disk. You can install it
there either from [[THEWIRE.O88]] using **Add to Disk** to a hard disk, or from
the four 1.44 MB installer floppies using [[DUKEINST.O88]]. Double-click
**DUKE3D.O88**, or double-click a `.GRP` file, to start the game. The window
shows `Loading Duke3D...` while the engine and game data load.

Duke Nukem 3D needs:

- the 286-and-later system on a 386 or later processor (a 387 maths coprocessor
  is used if present and is not required);
- at least 5.5 MB of free extended memory above the first megabyte (an 8 MB
  machine or larger);
- `DUKE32.BIN`, the 32-bit engine, in the same folder as `DUKE3D.O88`;
- `DUKE3D.GRP`, the game data file, in the same folder, in `\DUKE3D` or at the
  root of drive C.

## Window or full screen

Duke Nukem 3D starts in a 320 by 200 window. On VESA screens with 256 colours
it uses its own palette; on VGA or EGA 16-colour screens it dithers cleanly,
and on black-and-white screens it draws in monochrome halftone dots.

Press **Alt+Enter**, or choose **Game > Full Screen**, to switch to 320 by 200
VGA Mode 13h. Press **Alt+Enter** again to return to the window. Full screen
needs a VGA-compatible adapter; without one the item is greyed.

## Sound

With [[SOUND.DRV]] loaded and a Sound Blaster or AdLib in the machine,
Duke Nukem 3D plays digital sound effects through Sound Blaster DMA and MIDI
music on the OPL2 or OPL3 FM chip:

| Card | Sound effects | Music |
|---|---|---|
| Sound Blaster 16 | 16-bit stereo | FM, stereo on OPL3 |
| Sound Blaster Pro | 8-bit stereo | FM |
| Sound Blaster / 2.0 | 8-bit mono | FM |
| AdLib | none | FM |

Without a sound card the game runs silently. Set volumes inside Duke Nukem 3D's
own menu under **Esc > Options > Sound**.

## Keys

| Key | What it does |
|---|---|
| Arrow keys | Move and turn |
| Ctrl | Fire weapon |
| Space | Open doors, use switches |
| Shift | Run |
| `A` / `Z` | Jump / Crouch |
| `,` and `.` | Strafe left / right |
| `1` to `0` | Select weapon |
| `[` and `]` | Select inventory item |
| Enter | Use selected inventory item |
| Tab | Automap |
| Esc | Game menu (New Game, Options, Load, Save, Quit) |

In full screen the mouse turns and fires as well.

## The Game menu

| Item | Key | What it does |
|---|---|---|
| Full Screen | Alt+Enter | Switches to Mode 13h fullscreen and back |
| Pause | | Pauses the game until chosen again |
| Quit | | Exits Duke Nukem 3D cleanly |

## Good to know

- **"Needs kern_mega + 386+"** means the real-mode kernel booted instead of
  `kern_mega`.
- **"Need 5.5MB extended RAM"** means less than 5.5 MB of contiguous memory is
  free above 1 MB. Close other programs or add memory.
- **"Needs a 386+ CPU"** means the processor is a 286.
- **"No DUKE3D.GRP found"** means no `.GRP` data file was found in the folder
  or root directory.
- Duke Nukem 3D (`chocolate_duke3D`) is distributed under the GNU General Public
  License version 2 (`COPYING`), with Build Engine components under Ken
  Silverman's Build License (`BUILDLIC.TXT`). The Shareware v1.3D data file is
  distributed unmodified.
