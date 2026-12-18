# How Volt Rally was built

![Pine Pass on kern_mega, captured in QEMU](volt/pine-pass.gif)

Four cars round the first bend of Pine Pass. This sequence was captured
from the VGA demo with `python3 tests/volt.py voltmega --replay --course 2`.
The GIF follows guest step counts. It is a visual record, not a clock test.

## From a fixed track to a moving camera

[The first version](https://github.com/jggonz/os8088/blob/5fb6ff877bbdec5ec105da58e72552f1faa0c25e/docs/volt/voltmega.png)
fit a whole lap on screen. In three seconds it presented 55 frames on
each XT adapter. A larger track needed the camera to follow in two axes
without copying an entire screen over the 5150 bus each tick.

The new 768×512 courses use 8×8 cells. The camera moves in whole cells,
looking ahead according to the car's velocity. Turning at rest keeps the
camera steady. The course selector draws the actual road and launch flags
from the same 96×64 array that the tires sample. The host generator packs
four maps. Only the selected map occupies a 6144-byte decode buffer.

![Course selector with the original generated logo](volt/voltmega-title.png)

We used painted curbs and spectator stands to frame the road, inspired by
[the racing views in Circuit Superstars](https://www.pcgamer.com/circuit-superstars-review/).
[Super Woden GP 2](https://store.steampowered.com/app/2083210/Super_Woden_GP_2/)
also suggested giving each venue its own landscape. Dock Run has container
stacks and open water, Ridge Cut has rocks, Pine Pass has trees and Neon
Bay has illuminated rooftops. The [art sources](../apps/volt/art/README.md)
include the title prompt and instructions for rebuilding the graphics.

## Drawing on the XT

Excitebike's 6845 scrolling code provided an example of keeping an
8192-byte ring in each bank. A cell spans one aligned word on each line.
Changing the display start and painting the entering rows and columns lets
the rest of the track stay in place. Hercules keeps independent histories
for both pages when the second is available.

An early CGA capture exposed trails. The car code had counted bytes as
words. A later version erased the car before drawing the next one, leaving
a gap long enough to see on the CRT. CGA now restores each old footprint
in a 16 KB RAM mirror and copies the patches after the new cars are drawn.
A single-page scan can still catch a partial update. The VGA edition
requests 64000 bytes while fullscreen to compose a complete frame before
copying it to video memory.

![Jump above the Dock Run straight on CGA](volt/voltcga-jump.png)

At three logical pixels per step or faster, a striped ramp launches the
car. The higher the entry speed, the longer the flight. The car keeps its
takeoff velocity, clears ground collisions and casts a shadow on the road.
The HUD shows AIR. Each circuit has two ramps per lap.

## Checks and measurements

Run `make voltdisk` for 360, 720, 1200 and 1440 KB disk images. With the
system disks and MartyPC built, run `python3 tests/volt.py` followed by
each package stem. Measurements cover three guest seconds during each
demo, including the first launch. A sample can begin or end between a
simulation step and presentation.

| Package | Course | MartyPC 4.77 MHz 5150 frames | Steps |
| --- | --- | ---: | ---: |
| voltcga | Dock Run | 51 | 54 |
| volt640 | Ridge Cut | 52 | 55 |
| voltherc | Pine Pass | 42 | 53 |

![Hercules on Pine Pass](volt/voltherc.png)

The two host rows run with
`python3 tools/os88test.py soak -k voltphysics -k voltscroll`.
Unicorn checks steering, braking, rockets, launches, landings and finishes
on all four courses. The drawing check compares scrolling with full
redraws on the same game state, including frames across the first ramp
and page changes. Removing the CGA patch flush made this check fail.

The XT guest runs exercised manual input, pause and resume, camera travel,
jumping and desktop return. The color CGA run also finished and advanced a
level. QEMU verified Neon Bay on kern_mega, including staging allocation
and cleanup. Physical boards, dual-card Hercules and Bochs remain untested.
