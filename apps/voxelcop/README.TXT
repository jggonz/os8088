VoxelCopter for os8088
======================

32-bit voxel-terrain helicopter game for kern_mega.

Requirements
------------
- os8088 kern_mega kernel (protected mode)
- 386 or newer CPU
- At least 2 MB contiguous extended RAM (uses up to 4 MB arena)
- Optional: SOUND.DRV for PCM effects and OPL2/OPL3 music
- Optional: JOYSTICK.DRV for game-port analog/flight-stick control

Display Modes
-------------
- Windowed 320x200 (VESA 8bpp, VGA/EGA 4bpp, or mono 1bpp)
- Fullscreen VGA Mode 13h (320x200x256) via Alt+Enter or Game > Full Screen

Controls
--------
- Arrow keys: Pitch forward/back, roll or bank left/right
- W / S or +/-: Collective / throttle up and down
- A / D or Q / E: Yaw left / right
- Space / Ctrl: Fire weapon
- P or Game > Pause: Pause / resume
- Alt+Enter: Toggle fullscreen Mode 13h
- Esc or Game > Quit: Quit

Joystick
--------
When JOYSTICK.DRV is loaded, stick A steers pitch/roll, buttons fire, and
flight-stick throttle, rudder, and hat switch are mapped automatically.
Keyboard controls always remain active alongside the joystick.

Missions
--------
Select a mission from the Game menu:
- Mission 1: Emerald
- Mission 2: Canyon
- Mission 3: Frost
- Mission 4: Volcano

Benchmark
---------
Choose Game > Run Benchmark to run the built-in rendering benchmark.
