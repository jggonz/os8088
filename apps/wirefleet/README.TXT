WireFleet -- Two PCs. Two fleets. One winner.

Join two PCs with a null modem cable, 2400 baud, 8N1, no flow control.
Keep the serial mouse on one port and use the other for the game. Open
WIREFLET.O88 on both PCs: each one looks for the other by itself, on
whichever COM port is free, and says when the opponent is found. With no
serial mouse (the arrow keys driving the pointer), or a mouse that has
not moved yet, it may ask which port the cable is on: choose Link /
Connect COM1 or COM2, which uses that one port only. Link / Automatic
starts looking on both again.
Opened by a WireGames room, it is linked over the network instead.
The Link menu then leaves the room for the cable.

Open WIREFLET.O88. Place five ships on the left grid. They may touch, but
must not overlap or extend off the grid. Select a ship with 1-5 or click
its name. Click a square, or move with arrows and press Enter to place it.
R rotates. Right-click a placed ship to remove it. A auto-places all five;
C clears the fleet. Y readies and locks it; N begins a new fleet.
After both captains are Ready, the lower match identity takes the first
turn. Select a square in enemy waters and click Fire, or use arrows and
Enter. A missile launches from one of your ships and crosses to the
square; it explodes on a hit and splashes on a miss, on both PCs, and
the result shows when it lands. Misses are dots, hits are crosses, and
sunken ships are marked.
The defender judges each shot; unhit ship positions stay on that PC.

T opens chat. Enter sends up to 32 characters; Escape cancels. If the
cable goes quiet, firing pauses while fleets and the pending shot stay
in memory. Reconnect the same opponents to continue. A history mismatch
pauses the match rather than guessing whose board to keep.

S saves FLEET.WFL through the file chooser; O loads a saved match. Save
on BOTH PCs before closing. Load each PC's own file; each looks for the
same opponent by itself.
The local fleet, both shot grids, turn, peer identity and pending command
are preserved. Files contain your private fleet; do not give one to the
opponent. N starts a fresh match. Before the first shot the other PC
follows by itself; after a finished match both captains press N.

H opens controls/About. M mutes or enables every sound. U turns the
music off or on by itself; it goes quiet while a launch, an explosion
or a splash plays. The system Sound setting selects PC Speaker, AdLib
or Sound Blaster: AdLib plays the music in three voices, a Sound
Blaster also plays sampled effects, and the PC Speaker plays the tune.
F or Alt+Enter toggles fullscreen. CGA fullscreen uses cyan, magenta,
white and black; the CGA desktop and Hercules use monochrome artwork.
Escape returns from fullscreen. S/O return to the desktop file chooser.

The host builds four standalone application disks with make wirefleetdisk.
The design contract is SPEC.md section 114; the story list and build diary
are docs/plans/WIREFLEET-PLAN.md and docs/HOW-WIREFLEET-WAS-BUILT.md.
Sampled effects: CC0, by Kenney (www.kenney.nl) and Thimras.
