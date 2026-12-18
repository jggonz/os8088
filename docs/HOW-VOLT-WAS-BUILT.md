# How Volt Rally was built

The 5150 sets the cost of moving the camera. A fixed circuit lets us draw
the scenery once and save the pixels under four small cars. WireBall's FSX
bracket and per-page damage tracking provided the starting point.

CGA's 640-pixel mode gives each pixel one bit. We split the XT editions
so the player can choose between four inks and fine outlines. Hercules
gets its own wireframe art. The 286 edition keeps the same racing rules
and uses a packed VGA framebuffer through the kernel's video selector.

## From logo to race

The [original title](../apps/volt/art/README.md) became four run-length
encoded strips. The race screen uses road masks shared with the physics
and a table of bank offsets for each scanline. On CGA the blitter selects
one of two pre-shifted masks for each of sixteen headings. It combines
the body tint and bright trim with the saved pavement a word at a time.
The bright cyan, magenta and white palette comes from port 3D9h.

![VGA title](volt/voltmega-title.png)

The first grid capture showed a rival obscuring the player. Drawing the
player last and restoring the saved rectangles in reverse order keeps
the car visible. A flashing car now tells the driver a rocket connected.

![Hercules demo on Dock Run](volt/voltherc.png)

## Guest checks

Run `make voltdisk` and open a package on drive B. The disk is available
at 360, 720, 1200 and 1440 KB. The 360 KB build fits all four editions.
The game uses no separate runtime asset files.

With the system images and MartyPC built, run `python3 tests/volt.py`
with each stem below. The 4.77 MHz MartyPC 5150 run counts presentations
and simulation steps independently over three guest seconds of active play.
A sample can begin or end between simulation and presentation.

| Package | Adapter | Frames | Steps |
| --- | --- | ---: | ---: |
| voltcga | CGA color | 55 | 55 |
| volt640 | CGA high resolution | 55 | 54 |
| voltherc | Hercules | 55 | 54 |

![Color CGA on Ridge Cut](volt/voltcga.png)
![High resolution CGA on Dock Run](volt/volt640.png)

The tests checked driving, firing, pause and resume on XT, plus a three-lap
demo finish and restart on color CGA. The VGA run used QEMU and kern_mega
for mode entry, circuit selection, demo play and desktop return. It gives
no 286 speed measurement. Physical boards, dual-card Hercules and Bochs
remain unverified.

![VGA on Ridge Cut](volt/voltmega.png)
