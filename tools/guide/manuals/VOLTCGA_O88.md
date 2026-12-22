# Volt Rally

Volt Rally is a top-down combat racing game. Four cars race three laps of a
circuit, and you have five rockets a lap to fire at the other three. Pass the
gates in order, stay on the road, and use the striped ramps to fly over the
traffic. After a race, whatever your place, Enter moves on to the next circuit.

The game comes in four editions, one for each kind of display. This page is
the manual for all four:

| File | Display | Picture |
|---|---|---|
| `VOLTCGA.O88` | CGA, EGA or VGA | 320 by 200, four colors |
| `VOLT640.O88` | CGA, EGA or VGA | 640 by 200, black and white |
| `VOLTHERC.O88` | Hercules | 720 by 348, wireframe art |
| `VOLTMEGA.O88` | VGA, on kern_mega | 320 by 200, 256 colors |

The four play the same races with the same cars and the same keys.

## Starting Volt Rally

The editions are in the `GAMES` folder. Double-click the one for your
display. A small window called Volt Rally opens and names its edition.
Press Enter, click the window, or press Alt+Enter to go full screen. If the
display cannot show that edition's picture, a message says
`Display unavailable`. `VOLTMEGA.O88` says `Requires kern_mega` on the
other kernels.

Music and sound effects play through a Sound Blaster or an AdLib chosen in
the Control Panel's Sound page. On the PC speaker you hear the engine and
the race cues one at a time.

## The title screen

The title shows the circuit and a small map of it, with its two ramps a lap
marked. Tab picks the next circuit: first the circuit files beside the game,
then the four built-in circuits, Dock Run, Ridge Cut, Pine Pass and Neon Bay.
Enter opens the garage. D runs a demo in which the computer drives; you can
still fire rockets with Space. Esc goes back to the window on the desktop.

## The garage

Left and Right choose one of eight cars: the Pontiac Fiero GT, Trans Am and
Firebird Formula, the Ford Mustang GT, the Chevrolet Camaro IROC-Z, the BMW
M3 E30, the Jeep Wrangler and the Mercedes-Benz 280 GE. Bars show each
car's top speed, acceleration and speed off the road. Enter starts the race
and Esc goes back to the title. The car you chose stays chosen until you
close the game.

## Racing

Up accelerates, Down brakes and Left and Right steer. Space fires a rocket
along the nose of the car. On mono, your car is the white one; on VGA, follow
the gold pointer.

At speed on dry road, tap Down as you turn and the rear slides out; the HUD
shows `DRIFT`. Get back on Up while sliding, then release the turn to let the
tires grip, or tap the other direction to catch the slide sooner. Hit a
striped ramp at speed to fly over the traffic; the HUD shows `AIR`. If you
hit the edge of the road the car stops: turn away before you accelerate
again.

The HUD shows the circuit, the lap, your place and the rockets left. P
pauses and resumes. Esc goes back to the title.

After the finish, Enter opens the garage for the next circuit and R races the
same circuit again with the same car.

## Keys

| Key | Where | What it does |
|---|---|---|
| Enter | title, results | Opens the garage |
| Enter | garage | Starts the race |
| Tab | title | Picks the next circuit |
| D | title | Runs a demo |
| Left, Right | garage | Choose a car |
| Up, Down | race | Accelerate, brake |
| Left, Right | race | Steer |
| Space | race, demo | Fires a rocket |
| P | race | Pauses and resumes |
| R | results | Races the same circuit again |
| M | anywhere | Turns the music on or off |
| S | anywhere | Turns the sound effects on or off |
| F | title, `VOLTCGA.O88` | Switches between smoother scrolling and full background detail |
| C | title, race, `VOLTCGA.O88` | Picks the next of four color sets |
| Esc | | Goes back to the title, then to the desktop |

## Circuits

Three circuits come as files of their own: [[FERRY.VRC]] (Ferry Point GT),
[[NIGHT.VRC]] (Afterhours V8, raced at night, with moving headlights on VGA)
and [[WASHOUT.VRC]] (Washout Rally). In Washout Rally you can take the longer
dry path on the left or ford the water on the right; the Jeep and the
Mercedes lose less speed in water. Put a circuit file in the same folder as
the game and Tab finds it.

## Sound

Each circuit has its own music, played on the title, garage, pause and
results screens. Races and demos play the engine and effects only. With a
Sound Blaster each car has its own sampled engine: listen for the shifts and
lift off the throttle to hear it change. On an AdLib the engine is FM.

For music of your own on a Sound Blaster, put `TITLE.PCM` or `GARAGE.PCM`
beside the game, prepared on another computer with `voltpcm.py` from
os8088's tools. Without them the built-in music plays. A hard disk holds
longer songs.

## Good to know

- On `VOLTCGA.O88`, F works only when about 104KB of extra memory is free.
  The color sets in C start with bright green, red and yellow on black; the
  first three show your car in yellow, and the cyan and magenta set shows it
  in white.
- Music, sound, color and car settings last until you close the game.
- In The Wire, put the game and its circuits on the same disk. They share
  the `VOLT` folder. After the first one the Save dialog opens inside that
  folder: double-click `..` to leave it before you save the next, or the
  circuit goes into a second `VOLT` folder and the game does not find it.
