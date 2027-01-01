# How Prism was built

[Delivery plan](plans/PRISM-PLAN.md) · [Viewer contract](../SPEC.md#152-prism--a-gallery-of-moving-geometry-and-ray-tracing-appsprism-prismo88) · [Controls](../apps/prism/README.TXT)

![Aurora Jewel](prism/jewel.gif) ![Sunset Drive](prism/road.gif) ![Chrome Valley](prism/scan.gif)

Aurora Jewel, Sunset Drive and Chrome Valley on an emulated XT with VGA.
The first two loops use consecutive single steps. The third shows a
ray trace developing in strips. All three play faster than the XT.

## Thirty pictures from one floppy

Run `make prismdisk`, put the matching Prism image in drive B and open
`PRISM.O88`. Press **T** to take a tour. Press **Space** to hold a
picture, then **.** to watch a single rotation step or the next strip
of a ray trace. The guest computes every picture with 8086 integer
instructions. There are no stored frames.

![All 30 Prism pictures on XT VGA, in the order shown in the table](prism/gallery.png)

| Tab | 1 | 2 | 3 | 4 | 5 | 6 |
| --- | --- | --- | --- | --- | --- | --- |
| [Solids](../apps/prism/solids.inc) | Aurora Jewel | Mosaic Cube | Gyroscope | Double Helix | Hypercube | Torus Knot |
| [Rays](../apps/prism/rays.inc) | Chrome Valley | Ringworld | Neon Horizon | Pearl String | Twin Moons | Aurora |
| [Curves](../apps/prism/curves.inc) | Trefoil | Sunset Drive | Spirograph | Vortex | Ripple Field | Wind Trees |
| [Effects](../apps/prism/effects.inc) | Star Flight | Bell Fountain | Fireworks | Neon Harbor | Orrery | Plasma Globe |
| [Fractals](../apps/prism/fractals.inc) | Mandelbrot | Julia Lace | Burning Ship | Sierpinski | Persian Carpet | Dragon Fold |

## One worker and five drawing routines

Wireframe (§78) already puts a spinning object in a desktop window.
Fractal (§40) keeps the last picture while a worker computes more of it.
Prism combines the two ideas. Three parallel worktrees built the models
and effects, the ray tracer and fractals, and the curves and drawing
tests. The viewer and shared rasterizer grew in the integration tree.

A collection supplies a drawing routine and six names. The viewer's
`pr_draws`, `pr_names` and `pr_modes` tables select the routine, labels
and frame or strip mode. A study gets a 256 × 144 logical canvas, the
angle, frame number and CPU tier. It uses the Wireframe sine table
and three calls for points, lines and horizontal spans. The rasterizer
maps 144 logical rows to 60 on CGA, 90 on Hercules, 102 on EGA and 144
on VGA. It writes the display planes in package memory.

The worker draws without holding the desktop graphics lock. A complete
motion frame costs one page swap and one blit. A new still starts on a
cleared page. Later strips update only the affected rows. The controls
stay put. Clicking another study while a strip is being computed cancels
the old result. A repaint can restore the published picture immediately.

The ray tracer follows parallel rays into the scene. It tests for the
nearest surface and can follow a second ray from a mirror. In Chrome
Valley the central ball reflects the checkerboard and nearby spheres.
On an XT the tracer samples once per 2 × 2 block, on a 286 once per
2 × 1 block, and on a 386 or later once per pixel. The three escape-time
fractals follow the same rule. The other fractals keep their full detail.

| MartyPC 128 KB, small kernel, CGA | 86Box 286, protected mode, VGA | 86Box 386, VGA |
| --- | --- | --- |
| ![CGA](prism/128k.png) | ![286](prism/286.png) | ![386](prism/386.png) |

## What the XT can draw

Each page reserves 18,432 bytes. The 15,778-byte program and both
pages need 52,642 bytes, leaving 12,382 under the 65,024-byte limit.
The compressed file is 10,247 bytes. On a 128 KB MartyPC 5150 with
`kern_small` the loader allocated 52,736 bytes. Chrome Valley finished
all 72 bands and closing the viewer released the slot and memory.
On the 128 KB VGA XT with `kern_big` the loader showed “Out of memory”
and left the desktop usable. No kernel or SDK changes were needed.

These measurements count committed motion frames during 240 display
refreshes per scene on MartyPC at 4.772727 MHz. They include drawing,
presentation and scheduling. The rate is frames divided by guest time.

| Adapter | Study | Frames | Guest cycles | Frames/s |
| --- | --- | ---: | ---: | ---: |
| CGA | Aurora Jewel | 25 | 19,045,826 | 6.26 |
| CGA | Vortex | 36 | 19,065,924 | 9.01 |
| VGA | Aurora Jewel | 11 | 19,061,440 | 2.75 |
| VGA | Vortex | 14 | 19,046,020 | 3.51 |

VGA redraws were visible over four to five refreshes. CGA took one
or two. A separate 60-refresh single-step test settled with no transient
pixels inside Prism in all four cases. On XT VGA, resuming Chrome Valley
after its first band took 43,960,178 guest cycles to finish, about 9.2 s.
All measurements are from emulation.

## Two bugs worth keeping a test for

A reference projection caught a stray closing line in Torus Knot. Shifting
the last angle as a word read past the sine table. Wrapping the low byte
brought the endpoint back to the start. The host test checks that all
three coordinates match.

A window can disappear between computing a frame and putting it on screen.
An early build spent a queued step before the window manager accepted
the update. The worker now retries the first picture and only consumes a
step on publication. A scratch test injected failed clipping and hidden
windows, and exercised resuming a paused tour. All 49 cases failed
before the fix and passed after it. The desktop test also steps from a
finished picture and checks that only the first band remains.

Run the repeatable checks with `python3 tools/os88test.py soak -k prismhost -k prism`.
