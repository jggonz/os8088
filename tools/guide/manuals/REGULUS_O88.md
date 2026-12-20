# Regulus Run

Regulus Run is a 3D space roguelite for the IBM PC and XT. You fly a small
ship from system to system across a galaxy, trading, fighting, salvaging
and jumping through lanegates, and a run lasts until your ship is lost or
you finish your pilot's end mission at Regulus, the star inside the sphere
built round it. It
plays full screen on a Hercules, CGA, EGA or VGA display.

## Starting Regulus Run

Regulus Run has a disk of its own, and is in the `REGULUS` folder of the
everything disks. Double-click `REGULUS.O88`. Its window shows a picture of the game: press Enter, click the
picture, or choose **Fly** on the **Game** menu to take the game full
screen.

The front screen lists nine save slots, picked with the keys 1 to 9. Choose
**NEW RUN** (or **CONTINUE** on a slot with a run in progress) to fly a run,
or **QUICK SKIRMISH** to fly one system outside a run: Regulus itself, or
a system made from a four-digit seed (type it, or press R for a new one),
shown by its star's name. O opens the options, D deletes a slot, and Esc
goes back to the game's window on the desktop.

## In a run

Press F1 in flight for the help pages, which teach the controls. W and S
set the throttle, the arrow keys steer, and Space fires. F8 or P pauses the
game. F10 saves the run where you are. Esc asks `LEAVE?` first, and a
second Esc saves and leaves for the front screen.

## Files

The save slots and the options are kept in `SYSTEM\APPDATA` on the disk the
game was started from: one file a slot, `REGULUS1.SAV` to `REGULUS9.SAV`
(1KB each; an empty slot has no file), and `REGULUS.CFG`. Deleting a slot
deletes its file, and a slot file copied, moved or deleted in the file
manager shows up as that slot at the next start. A slot's details are read
when you stop on it on the front screen. F9 saves a recording of the flight
beside the game, as `FLIGHT00.RRC` and onwards.

## Good to know

- It needs kern_big or kern_mega, and says so on the 128KB machine's system.
- It is made for a machine with 640KB of memory.
