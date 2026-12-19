# How Volt Rally was built

![Pine Pass on kern_mega, captured in QEMU](volt/pine-pass.gif)

The preview shows seven seconds from the Pine Pass demo. We took every
other sample of the 60 Hz QEMU recording for this 30 fps GIF.

## Choosing the color CGA palette

Press **C** on the title, in a race or while paused. Each press changes
the palette without repainting the course. The choice stays active
until the package closes. These are four MartyPC captures of the same
paused Pine Pass race, in cycling order.

| Black (default) | Gray |
| --- | --- |
| ![Black road](volt/palette-0.png) | ![Gray road](volt/palette-1.png) |
| Blue | Classic |
| ![Blue road](volt/palette-2.png) | ![Cyan and magenta](volt/palette-3.png) |

The first three choices use bright green, red and yellow. Black keeps
the red rivals legible and yellow approximates the VGA driver's gold.
The gray option gives the asphalt a lighter tone. The last option
restores the original cyan, magenta and white inks. The title lettering
and ramp arrows now use the driver's ink. The HUD colors separate
position from ammunition.

On native CGA, one write to the color-select register changes the
display. EGA and VGA mode 4 use BIOS palette calls. The test cycles all
four choices and compares the returned screen byte for byte. The first
HUD pass measured 17.83 presentations/s in the Pine Pass run. Checking
whether the car is airborne instead of redrawing the same AIR text at
every height restored 18.02 presentations/s.

## Removing camera judder

The [earlier scrolling build](https://github.com/jggonz/os8088/commit/7e030ab9fb0d0b9d856f0c58b2eaf735a056c954)
advanced the camera a whole tile at a time. Steering also changed the
camera lead, so a turn could move the scenery twice as far as a straight.

VGA now samples the previous and current 8.8 positions at quarter ticks.
IRQ0 adds elapsed periods to a counter. The foreground loop advances
physics every four periods, skips missed presentations and interpolates
the cars, jumps and rocket. A scanline contains 39 whole tiles plus
two clipped edges that add up to eight pixels. The camera tracks a
fixed point on the car and clamps at the map boundaries.

![Pine Pass in the default color CGA mode, captured on MartyPC](volt/pine-cga.gif)

For VOLTCGA, copying every line of a full-detail map gave 11.8 fps on the
5150. Writing one CGA bank at a time also left alternating rows at different
positions during the copy. Pairing scanlines and skipping empty margins
gave 11.1 fps. We dropped both experiments.

The default color CGA renderer keeps two 48 KB course images, offset by
two pixels. Each packs two terrain lines into one, leaving the other
scanline for vehicle detail. Each frame transfers 7,680 background bytes
plus the second bank's moving objects and any changed HUD. Stamping the
cars into the cached course before copying, then undoing the changes in
reverse order, keeps overlapping cars from leaving tracks. A scan can
still catch part of a sprite update on single-page CGA.

Press F on the title for full background detail. This mode also works
when either memory request fails. In full detail and on the monochrome
XT editions, the 6845 advances one word horizontally and one bank row
vertically. Vertical scrolling now uses two logical pixels per unit.
Only the road snaps to a horizontal word. The cars and rocket share
the driver's exact horizontal reference, so passing a word boundary
does not make the driver oscillate on a straight. Road markings can
be up to four pixels away from their ideal horizontal position.
The HUD reuses expanded glyphs and copies contiguous scanlines, split
at bank wrap. The old sprite damage width now matches the three words
that the blitter actually writes.

We sampled 16 seconds of the Pine Pass demo at 60 Hz on both builds.
Presentations come from the game counter. Camera changes count pairs
of successive samples with different origins, including stationary
stretches at the map edge.

| Emulator | Presentations/s before → after | Camera changes/s before → after | Largest sampled change on either axis |
| --- | ---: | ---: | ---: |
| QEMU VGA | 18.2 → 72.8 | 12.7 → 57.0 | 16 → 3 px |
| MartyPC 4.77 MHz CGA | 17.7 → 18.0 | 12.1 → 17.8 | 16 → 6 px |

After the first rewrite, the full-detail camera changed 15.1 times per
second and still moved by eight pixels horizontally. The final color
CGA recording showed 19 two-pixel moves, 135 four-pixel moves and 130
six-pixel moves, measured on the larger axis.

Both simulations held 18.2 steps/s. MartyPC sampling used guest cycles.
QEMU sampling used host time with encoding deferred until after capture.
Two of 960 new QEMU reads missed their deadlines by over one frame.
QEMU throughput does not predict the frame rate of a physical 286.

## Moving the cars one pixel at a time

![Earlier CGA renderer on the left and revised cars on the right](volt/cga-cars.gif)

Watch the cyan rival at the first ramp. The left side shows
[the previous build](https://github.com/jggonz/os8088/commit/3e1687d82d75b626ab1eb4803c096479680f78c5).
The right side shows the same demo with the cars drawn at pixel
resolution. We aligned the recordings by their simulation counters.
Both recordings sampled the screen at 60 Hz. The preview runs at 30 fps.

The old cars jumped between two horizontal positions per display word
and could only start on an even line. The new renderer expands each
heading into four masks per byte at race start. On an odd start it
reverses the source row order and advances the even destination by one
line. All cars share a camera reference that retains the one-pixel
offset discarded by the terrain.

Clearing the old cars directly in CGA memory made them flicker. The
first movable buffer now includes an 8 KB area for odd scanlines. Both
course claims together use 104 KB, and the package scratch space grew
by 1,536 bytes. The first implementation switched banks for every pair
of rows and measured 17.52 presentations/s. Drawing each bank in one
pass per car restored the previous 18.02 presentations/s on the 4.77 MHz
5150 demo. A host check compares all 16 headings at four horizontal
offsets and both row parities against the original vehicle art.

## From a fixed track to a moving camera

[The first version](https://github.com/jggonz/os8088/blob/5fb6ff877bbdec5ec105da58e72552f1faa0c25e/docs/volt/voltmega.png)
fit a whole lap on screen. In three seconds it presented 55 frames on
each XT adapter. A larger track needed the camera to follow in two axes
without copying an entire screen over the 5150 bus each tick.

The 768×512 courses use 8×8 cells. The course selector draws the actual road and launch flags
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
each package stem. The original scrolling measurements below cover three guest seconds during each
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

## Garage and a fifth course

The [Ferry Point plan](plans/VOLT-PLAN.md#ferry-point-gt-and-the-garage)
starts from the same ordered gates and two launch strips on all four
adapters. Driver choice changes three limits in the shared simulation.
The [side elevations](../apps/volt/art/garage.png) and
[heading sheet](../apps/volt/art/cars.png) use a common paint ramp.

Color CGA ran out of space with the extra route and garage. The packed
title now expands into the map buffer before the selected map loads.
The two stored sprite alignments are four pixels apart. The smooth
renderer still needs all three intermediate shifts. Testing every
within-byte position caught the error when I tried to omit one.

## Drawing the harbor

![The indexed Ferry Point world](../apps/volt/art/ferry.png)

A course-wide image gives each bend its own scenery. Reusing the XT
tile vocabulary for the VGA image left room for just seven more road
tiles and no more verge tiles. Instead the 256-color edition draws a
320-pixel slice of the indexed scene per scanline. Water highlights
cycle four palette entries. The course image stays clean. Turning or
braking at speed writes two marks into a 32-step history, projected
behind the cars on each presentation. They disappear over a straight
or during a jump as the history fills with empty entries.

## Delivering the game and tracks separately

Initially the two halves of the harbor were embedded PARTS. On QEMU the
three smaller vehicle parts moved above 1 MB while the scenery remained
in conventional memory. The request for independent downloads gave us
a better lifetime for the world. Each .VRC now names its own ordered
gates and carries its title, mini-map, surface rules via tile IDs, VGA
palette and eight compressed bands. Only the selected world needs space.
The VGA edition requests one 384 KB run with MEM_HUGE and eight selector
views. The XT only reads the prefix. Closing full screen frees the input
and world buffers. Closing the window releases the three vehicle parts.

The [course recipe](../apps/volt/art/README.md#adding-an-independent-course)
describes the workflow. FERRY.VRC is 64,323 bytes. Its independent Wire
archive installs in VOLT beside the chosen game. No website changes are
part of the build.

## Driving Ferry Point

![VGA garage on QEMU](volt/ferry/garage.gif)

The two gameplay clips follow the Fiero in the built-in demonstration
on kern_mega in QEMU. The first follows the field over the ramp. The
second follows the quay and the dogleg. The animation uses guest
quarter ticks to time the frames. Regenerate it with
`python3 tests/volt.py voltmega --replay`.

![Launch and turn](volt/ferry/start.gif)
![Quay and dogleg](volt/ferry/quay.gif)

QEMU showed 256 presentations in 64 simulation steps between the
start and the first turn. The car and portrait selectors and all eight
views of the scenery resolved above 1 MB. An early capture showed
orange asphalt. The guest test now checks the colors of the road and
water at the ramp, since a count of distinct colors missed this error.

MartyPC emulated a 4.77 MHz 5150 for the three XT editions. Each run
used `python3 tests/volt.py PACKAGE --course 4` and counted the first
three guest seconds of active racing after the initial frames.

| Display | Presentations | Physics steps | Garage |
| --- | ---: | ---: | --- |
| [CGA color](volt/ferry/voltcga.png) | 52 | 55 | [Profile](volt/ferry/voltcga-garage.png) |
| [CGA mono](volt/ferry/volt640.png) | 54 | 55 | [Profile](volt/ferry/volt640-garage.png) |
| [Hercules](volt/ferry/voltherc.png) | 48 | 55 | [Profile](volt/ferry/voltherc-garage.png) |

The 360 KB disk uses 204 of 354 clusters. All four geometries contain
the four programs, README and FERRY.VRC. The five Wire archives pass
the archive verifier. In QEMU, `python3 tests/volt.py voltmega --addons`
first booted the program without a course. A second disk contained a
bad gate count, a damaged stream and two valid files with different
names. Tab skipped the damaged files and cycled both downloads and all
four built-ins. These runs used local files. Live catalog installation
and physical display hardware remain untested.

## Racing after dark

Afterhours V8 runs under a freight line between the brick works and the
loading docks. The elevated track stops at the edge of each driving lane
so a car is always visible. Amber lamps pick out the doors and forklifts.
Cyan lamps mark the two curbs and cycle through the four animation inks.

[The course](../apps/volt/art/night.png) uses the same VRC1 band layout.
The headlights need to follow the car. The host projects the twin beams
at 16 angles into short horizontal runs. Each guest frame clips these runs
and brightens pavement under them before painting the cars. The beams
leave the lane lines, buildings, railings and HUD alone. Cars in flight
still light the road under them.

The first NIGHT.VRC is 41,098 bytes. All eight cars finished the new route
in the 8086 simulation. The Trans Am takes the first ramp in this
[QEMU demonstration](volt/night/night.gif).

## Following the wash

The [canyon](../apps/volt/art/washout.png) uses a common approach and
exit. The two intermediate gates at y=320 and y=192 accept either
x=88 or x=240. A driver can choose the dirt track on one lap and the
river on another. Two rivals take the western bypass. The remaining
rival and the demonstration car take the ford.

The river mask feeds the VGA scene and the traction grid. At the
centre of the crossing the Fiero is limited to 2 pixels per tick. The
Wrangler holds 3.25. The wake stores the surface under a tire at the
time of contact, keeping spray in the water as new puffs of dust start
on dry land. Airborne cars leave a gap in the trail.

The first draft took 74,426 bytes. Drawing cliff edges in two-pixel
steps and using two pairs of ruts brought WASHOUT.VRC down to 53,385
bytes. In the game the two intensities of a headlight span fit in one
bit alongside its length. With shorter bright cores, the VGA loader
can expand the package in place. The executable went from 81,175 to
51,655 bytes. The CGA undo log needs nine records for four cars, their
four shadows and one rocket. The rocket always travels at ground level.

The [authoring guide](../apps/volt/art/README.md#freight-lights-and-a-canyon-fork)
gives the commands to reproduce both maps. The three course archives
can each be installed separately with any of the four editions.

![Jeep running the ford in QEMU](volt/washout/washout.gif)

## Comparing the two new circuits

QEMU ran the Trans Am on Afterhours and the Jeep on Washout. Below are
MartyPC captures from a 4.77 MHz 5150. Both runs counted presentations
and steps over three guest seconds of active racing. Each linked
count opens a frame from the run. The XT
uses its tile atlas for the warehouses, rocks and river ripples.

| Display | Night frames | Steps | Washout frames | Steps |
| --- | ---: | ---: | ---: | ---: |
| CGA color | [52](volt/night/voltcga.png) | 55 | [52](volt/washout/voltcga.png) | 55 |
| CGA mono | [55](volt/night/volt640.png) | 55 | [54](volt/washout/volt640.png) | 55 |
| Hercules | [49](volt/night/voltherc.png) | 55 | [49](volt/washout/voltherc.png) | 54 |
| QEMU VGA | [Railway](volt/night/voltmega.png) | | [Ford](volt/washout/voltmega.png) | |

All eight cars completed three laps and six launches on each new track
in Unicorn. The driving checks also drive through both branches and
measure wet and dry speed separately. A held fire key can fire again
after an early hit. The XT capture test now releases it on the first
ammo change. All six XT captures passed with that input sequence.

The seven scoped checks passed, including heap movement. Reading the
four editions and three .VRC files back from each of the four disk
sizes reproduced the original bytes. The 360 KB disk now uses 304
of 354 clusters. The Wire verifier accepted seven separate archives.
QEMU skipped an invalid fork, malformed gates and bad compressed data.

## Scoring seven circuits

The original color CGA image used 47,124 bytes plus 17,856 bytes of
scratch. Only 44 bytes remained under the 65,024-byte package limit.
The original 360 KB game disk used 304 of 354 clusters. Reusing the
CGA scratch area for the packed maps at load time leaves room for the
same sequencer across the four displays.

[BeepBox](https://www.beepbox.co/3_0/) and
[Abundant Music](https://pernyblom.github.io/abundant-music/index.html)
were candidates for composing online. The game uses original patterns
written for the Sound Blaster FM voices. No third-party recording, online
service or music download is needed to build or run it. Excitebike's
claim and fallback paths illustrate how to share the sound router.

### Moving from short notes to guitar riffs

The first mix had a rising chime on every jump and a busy lead that
left little room for percussion. In the
[Super Cars II menu recording](https://www.youtube.com/watch?v=hAN1ole9WnU)
the guitar sets the rhythm, a snare fill brings in the band and a long
lead arrives later. [Supercars 3](https://github.com/jotd666/supercars3/tree/master/music)
has Amiga modules, including music from other racers.
[Megacars](https://github.com/Fidreus/megacars/blob/main/public/music/CREDITS.md)
lists tracker pieces such as Digital Rendezvous and Neon Techno.
[Turbo Mayhem](https://github.com/pietrorosa77/turbo-mayhem/blob/main/src/core/musicData.ts)
arranges its music in code. We used these as listening and design
references. All seven Volt Rally scores and instruments are original.

[The score source](../tools/voltscore.py) spells out each melody in
scale degrees. The player might spend just a few seconds in the
garage, so each song opens with its own synth hook, picked bass and
guitar rhythm. Stay on the screen to hear all 24 bars, including the
breakdown, solo and final chorus. The old snare and hi-hat used heavy
FM feedback that sounded like static. A pitched tom and a quieter rim
tap now share that voice. The kick has a voice of its own.

All seven themes run at 128 BPM. Each 24-bar loop lasts about 45 seconds.

| Circuit | Score |
|---|---|
| Dock Run | Redline Pier |
| Ridge Cut | Fault Line |
| Pine Pass | Over The Pines |
| Neon Bay | Night Circuit |
| Ferry Point GT | Slipstream |
| Afterhours V8 | Freight Train |
| Washout Rally | Storm Chase |

[The sequencer](../apps/volt/audio.inc) advances on the 18.2 Hz
fullscreen clock while the title, garage, pause or results screen
is up. Changing the course starts a new song. Starting a race or a
demo saves the position in the bar and releases all six music voices.
Pause or finish and the song picks up where it left off.

### Giving the engine a second voice

The first version held a single pitch down long straights and squealed
on every steering correction. On AdLib one FM voice follows engine speed
through three gears. The pitch eases into each shift, dips under cornering
load, varies at the rev limit and rises in the air. A second voice adds
a lower exhaust pulse under throttle. Lift or brake and it drops away.
All eight models have their own engine tone. Both voices stop at rest.

Two turns within four simulation steps can start a skid at speed. Hard
braking has its own higher squeal. The road channel also handles gravel,
water and impacts. A light bump gets a short knock. A faster collision
gets a crunch, and landing after a jump produces a quieter rebound.
A fourth voice lets a rocket launch and hit sound together. The PC
speaker gives race cues priority over the engine. M toggles screen
music and S toggles effects.

The new effects pushed Hercules and VGA past the room available for
decompressing their images in place. Every edition already had 6,144
bytes of zeros for the decoded course. Putting those bytes in BSS lets
the loader use that space before the game unpacks the selected course.
The CGA map bank stores 7,067 bytes in a 7 KB movable claim. The color
package uses 47,210 bytes plus 16,933 of scratch. All four packages
compress in place. `make voltdisk volt-wire` used 285 clusters on
360 and 720 KB media and 566 on both larger sizes. All seven archives verified.

### Optional menu recordings

The title and garage can each use a recording on a Sound Blaster.
The game checks the folder once on entering fullscreen. A missing
or invalid file leaves that screen on the selected course's score.
Changing the car or track keeps a recording playing. Pause and results
use the built-in score. On starting a race or demo, the game closes
the stream and releases its buffer before initializing the cars.

[The converter](../tools/voltpcm.py) uses FFmpeg to downmix local
audio to unsigned 8-bit mono at 22,222 Hz. It applies short ramps to
the ends and leaves headroom for the mix. It preserves the tempo of
the recording. The 128 BPM setting belongs to the FM scores.

For a hard disk, omit both timing options and copy the resulting
`TITLE.PCM` and `GARAGE.PCM` files beside the game. For a private
1.44 MB floppy, pick short passages. This example keeps all four
editions and all seven courses. Change the input paths and start
times to suit the music.

```sh
make voltdisk
python3 tools/voltpcm.py title /path/to/intro.mp3 --start 16 --seconds 20
python3 tools/voltpcm.py garage /path/to/garage.wav --start 8 --seconds 24
python3 tools/os88disk.py --size 1440 -o build/volt-local/volt.img \
    build/voltcga.o88 build/volt640.o88 build/voltherc.o88 build/voltmega.o88 \
    build/ferry.vrc build/night.vrc build/washout.vrc apps/volt/README.TXT \
    build/volt-local/TITLE.PCM build/volt-local/GARAGE.PCM
```

The driver consumes a 32 KiB DMA ring in place. Each idle tick can
replace one 8 KiB block behind the playback cursor. The game publishes
only complete transfers and rewinds at EOF. Short excerpts round down
to whole blocks. Full songs get silence up to the next block boundary.
The floppy and Wire targets never pick up local recordings automatically.

In QEMU with VGA and SB16, a trial floppy held 19.17 and 23.96 seconds
of audio. Both recordings looped while browsing. A FAT16 disk held
two full recordings totaling 15,368,192 bytes. In both captures the
recordings stopped at race entry. That build used FM for the race effects.

The `voltpcm` check builds a temporary disk with two generated tones.
QEMU's SB16 output measured about 347 Hz on the title and 694 Hz
in the garage after the first loop. Using the garage tone on the title
made the check fail. The test also checks the stream handle during
browsing, M and S, pause, race and demo entry, and release on exit.

### Recording the seven races

The [video gallery](https://github.com/jggonz/os8088/pull/500) uses
the VGA game under QEMU with SB16 and AdLib devices. Each clip opens
on the title. At three seconds the recorder enters the garage to browse
the cars. At 14 seconds the race starts and the music stops. The demo
driver steers while the recorder fires rockets. A four-second pause
brings the song back. After the third lap it resumes over the results.

The [recorder](../tests/voltreplay.py) timestamps each frame against
QEMU's audio sample count. The recorder now sends the SB16 and AdLib
devices to the same WAV output. Before launching a race it compares the music
position with the elapsed audio time. The recorder rejects a take
more than two sixteenths off tempo. All sound comes from the guest. The encoder
sets playback level and fades the final second. The seven clips have
640×400 H.264 video at 30 fps and 44.1 kHz stereo AAC.

Build the game and system disks with `make voltdisk build/mega.img`.
Run `python3 tests/volt.py voltmega --videos` with FFmpeg, libx264 and
AAC available. For one track, append its number from 0 to 6. The MP4s
stay under `build/volt-video/`.

The [audio test](../tests/voltaudio.py) runs the 360 KB disk on
MartyPC's 4.77 MHz 5150 with Sound Blaster. Each title used all six
music voices at 128 BPM. A drive down the first straight checked that
lifting cut the exhaust while the engine kept running, then braking
keyed the tire sound. The demos held the song position and used
only the four effects channels. These counts cover active play on color CGA.

| Circuit | Guest seconds | Frames | Simulation steps |
|---|---:|---:|---:|
| Dock Run | 3.009 | 51 | 55 |
| Ridge Cut | 3.008 | 52 | 55 |
| Pine Pass | 3.009 | 50 | 54 |
| Neon Bay | 3.007 | 51 | 55 |
| Ferry Point GT | 3.008 | 51 | 54 |
| Afterhours V8 | 3.008 | 51 | 54 |
| Washout Rally | 3.007 | 51 | 55 |

Deliberately expecting the next circuit's score failed on Ferry Point.
A check for silence on the starting grid also caught a rival bumping the
parked car at step 13. The test now samples the quiet interval after
that contact. It checks the independent switches, pause, results,
retry, partial FM allocation and release on exit. The three XT display
tests cover speaker fallback. Physical Sound Blaster hardware remains
untested.

### Rendering the engines

[Antonio-R1's engine sound generator](https://github.com/Antonio-R1/engine-sound-generator/tree/c76c5adb9e63f5a54fb0def3b97e8e0ac1a7dea1)
runs on the build host when authoring sounds. The [renderer](../tools/voltengine.mjs)
uses the MIT-licensed JavaScript worklet with a seeded noise source.
Normal builds assemble the [sample values](../apps/volt/art/engines.inc)
offline. To reproduce them with Node, run these commands from the repository root.

```sh
git clone https://github.com/Antonio-R1/engine-sound-generator build/engine-sound-generator
git -C build/engine-sound-generator checkout c76c5adb9e63f5a54fb0def3b97e8e0ac1a7dea1
node tools/voltengine.mjs build/engine-sound-generator > build/engines.inc
cmp build/engines.inc apps/volt/art/engines.inc
```

Each car has its own intake, exhaust, ignition and muffler settings.
The two banks of a V8 feed different header lengths. Centering the
worklet's crank jitter keeps its mean from shifting successive firing
times. Too much pipe reflection produced runaway feedback in early
renders, so the renderer checks the worklet output before normalizing it.

At 3,600 rpm, two revolutions take 1,470 samples at 44.1 kHz. Skip the
first eight cycles and average the next eight at the same crank angles.
Filter in the frequency domain to keep the end of each loop continuous
with its start. Mix the intake, block and outlet twice, once for a
closed throttle and once under power. The two 256-byte cycles per car
take 4 KiB for all eight cars. The tunings are creative choices for Volt.

### Playing a four-stroke cycle on the XT

The [engine player](../apps/volt/engine.inc) keeps pitch and throttle
separate. The high byte of the crank angle selects one of 256 samples.
Adding a larger increment advances the crank faster. Each unit of that
increment represents roughly 20 rpm at 11,111 samples per second. The
target comes from the same speed, gear, turn, ramp and limiter calculation
as the FM engine. Every 32 samples the increment moves toward that target.
A small variation in timing keeps a sustained note from locking to one pitch.

When a race starts, the player blends three intermediate cycles between
the selected car's overrun and power samples. The five cycles and a
page of silence sit behind the DMA ring in a single 6 KiB claim after
rounding. Lifting the throttle, braking or shifting up moves through
the blends toward overrun, keeping the crank angle. The foreground
writes 256-byte blocks and tops up to five blocks ahead of the completed
count. Stopping, muting, pausing or changing screens needs no disk access
to the engine samples. A refused stream leaves the two FM voices available.

On CGA the samples travel with the 7,067 packed map bytes in one
movable 11 KiB bank. On Hercules only the samples move, making room
for the decoded map. VGA keeps the samples alongside the code. The
color CGA package occupies 51,848 bytes plus 12,837 bytes of scratch,
leaving 339 bytes in its segment. The 360 KB and 720 KB disks use
299 clusters each. The 1.2 MB and 1.44 MB disks use 592 each.

The first sample loop took a branch every byte. It presented 41–42
frames in three seconds on the Sound Blaster 5150. Using XLAT eight
times before looping brought that to 43–45 frames. The table lookup
produced the same bytes for all eight cars in a host comparison of
the assembled players. The earlier FM run above had 50–52 frames.
The extra cost is visible in presentation on the XT. Physics still
advanced 54–55 steps per interval.

| Circuit | Guest seconds | Frames | Simulation steps |
|---|---:|---:|---:|
| Dock Run | 3.007 | 45 | 54 |
| Ridge Cut | 3.007 | 44 | 54 |
| Pine Pass | 3.005 | 43 | 55 |
| Neon Bay | 3.007 | 44 | 55 |
| Ferry Point GT | 3.008 | 44 | 55 |
| Afterhours V8 | 3.007 | 44 | 54 |
| Washout Rally | 3.007 | 43 | 54 |

The `voltaudio` row measured no new DMA underruns in these intervals
on MartyPC's 4.77 MHz 5150. It checks the live power and overrun pages
against the selected car in the package and exercises FM fallback by
forcing a single-cycle DSP. In QEMU, `voltpcm` isolated the SB16 output
from FM. On the Trans Am's second-gear pull, the RMS level in signed
16-bit sample units was 5,976 under power and 1,370 after lifting.
The demo kept playing past the 16-bit DMA counter wrap. Physical
Sound Blaster hardware remains untested.

## Braking into a drift

The old brake took four sixteenths of a pixel per step off the speed.
The tyres still shed half the old velocity every step, even under braking.
A car could leave marks yet track almost exactly where its nose pointed.

The player can now break traction by braking into a dry bend at speed.
The steering, sprites, headlights and rockets keep their sixteen headings.
A sliding car has 64 possible directions of travel. Each step the tyres
close the gap to the nose by one of those smaller angles, with a limit
of two sprite rotations (45 degrees) on the gap. The brake keeps the
same stopping power. A tap still works between two steering steps and
the player can go back to power while the car is sideways.

In the [physics check](../tests/voltphysics.py), the Firebird takes
Ferry Point GT with arrow keys alone. The first bend needs a left
correction after turning right. The western dogleg links a left slide
and a right slide. The car crosses the line first on step 301, after
both jumps, without touching another car, the verge or the rail.
The 8086 test also checks that a rocket flies along the nose when the
car is moving diagonally. The old build fails the sideways velocity check.

For the [side-by-side replay](https://github.com/user-attachments/assets/075bcb0b-8969-4da1-9cae-e02a015f3528)
we drove the first right turn a little deeper than in the lap above.
Both QEMU runs used the same keys on every step from the grid. Hold
Up for 57 steps, Down and Right for six, Up and Right for two, then
Up for two. Correct with Up and Left for four and accelerate out.

At step 65 both Firebirds point south and both speed settings read
74/16 pixels per step. The angle between the nose and measured velocity
is 7 degrees on the old build and 40 degrees with the new tyres.
Four steps later the old line clips the orange car. The sliding car
clears it and takes the lead on exit.

| Before, QEMU | Brake drifting, QEMU |
| --- | --- |
| ![Firebird before turn exit](https://github.com/user-attachments/assets/95b4ee35-49a4-41c0-9539-8b90aee0a334) | ![Firebird carrying speed across the bend](https://github.com/user-attachments/assets/2800b05e-83b2-453c-9c21-8de0706a9da7) |

The [full lap](https://github.com/user-attachments/assets/f6617227-2143-44ed-a978-61d9e5e47d6d)
and [BMW night drive](https://github.com/user-attachments/assets/9f66021b-3415-49fd-adbf-c3b6b9f1a6c9)
play at normal speed with guest audio. Watch the headlights as the
BMW changes direction on Afterhours V8. The lights follow the nose
while the rear tyres are still sliding.

The first color CGA run showed why the HUD needed a separate check.
Smooth scrolling could leave the old status on screen through a
whole slide. The renderer now remembers which of three states it drew
(grip, DRIFT or AIR) and updates the strip when that changes.

We measured the first bend under keyboard control on MartyPC's
4.77 MHz 5150. These short samples include the start from rest.
The physics clock kept running when a display missed a frame.

| Display | Guest seconds | Frames/s | Physics steps/s |
| --- | ---: | ---: | ---: |
| Color CGA | 4.256 | 16.92 | 18.33 |
| Monochrome CGA | 4.298 | 17.91 | 18.15 |
| Hercules | 4.297 | 15.13 | 18.15 |

Color CGA uses 65,015 bytes including BSS. The 360 KB disk grew from
299 to 300 of 354 clusters. All four disk sizes and seven Wire archives
built. All eight Volt checks passed, including a cold boot of color CGA.
[PR #503](https://github.com/jggonz/os8088/pull/503) has the captures
from each display and the verification commands. These runs used
emulators. Physical hardware remains untested.
