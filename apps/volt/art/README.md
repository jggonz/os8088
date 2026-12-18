# Volt Rally artwork

Original generated title.png, OpenAI image generation, 2026-12-18.
Exact prompt follows.

> Panoramic ultra wide 3:1 pixel art arcade game title strip. Solid black background. Huge legible slanted block lettering VOLT RALLY in yellow and ivory on left half with red speed ხაზes, aggressive low wedge shaped original red armored rally car with chunky tires, roof mounted twin launch tubes, big white headlights and cyan glass drifting towards viewer in three quarter perspective on right half. Stylized electric cyan lightning. 1980s arcade cabinet logo art. Very bold clean shapes and black outlines, flat 6 colors only. Entire artwork including lettering centered vertically in middle 55 percent of canvas with pure black empty areas above and below. No other text or marks.

Run `python3 tools/volttitle.py` from the repository root with Pillow to
regenerate packed title rows. Run `python3 tools/voltart.py` for the vehicle
rotations and ground shadows. Run `python3 tools/voltworld.py` with Pillow
and NumPy for the map streams, gates, 8×8 tiles and adapter palettes.
The five circuits and the car designs are original pixel artwork. The build uses only the checked-in results.

## The garage

The original pixel drawings in `tools/voltgarage.py` are the source.
Run it with Python, NumPy and Pillow to regenerate the indexed garage
and car sheets, silhouette masks and extended palette. Each sheet row
is one car in garage order. The 16 columns face clockwise from east.
The XT portraits use a separate 1-bit material mask. The XT race keeps
the high-contrast coupe for all models. No image service or extracted
vehicle graphics are involved. The game settings are fictional.

## Adding an independent course

Ferry Point is a worked example. It is data. None of its gates, title,
grid, palette or scenery is linked into the executable. Ship one new
8.3 .VRC beside any Volt edition. The title tries those files first,
then Tab cycles through the four original circuits and scans again.
No network access or executable change is needed on race day.

1. Copy [ferry.json](ferry.json). Give the course a short uppercase name.
   Lay out a clockwise 768×512 route. List the target gates **after**
   the grid, ending on (320,112). Leave an eastbound start straight
   and enough landing distance after jumps. AI targets each gate in
   order with a lane offset. Test the turns in both inside lanes.
2. Paint a 96×64 grayscale PNG of tile IDs. See [ferry-grid.png](ferry-grid.png)
   and §145.1. The v1 atlas is the 256 8×8 cells of terrain-vga.inc in
   order. Use the same IDs on all displays. Never renumber them for a
   new track. The XT renders that grid directly and VGA reads it for grip,
   rail collisions, title map and launches. A shoulder lasts two cells.
   For the original five layouts, `python3 tools/voltworld.py /tmp/course`
   recreates the atlas, built-ins, Ferry grid and adapter previews.
3. Paint an indexed 768×512 PNG against those coordinates.
   [voltferry.py](../../../tools/voltferry.py) projects pixels onto a
   rounded route. Signed distance locates asphalt, curbs and planks.
   Arc length spaces the dashes. Paint the road last. Check landmarks
   through a moving 320×192 viewport. A large object can dominate the
   map and barely appear during a lap. Use the game colors 0–115 from
   [ferry.png](ferry.png), then 116–191 for the scene, the last four
   cycling. Run `python3 tools/voltferry.py` to rebuild the master.
   These are original programmatic drawings informed by the supplied
   images. There is no generated-image prompt for them.
4. Run `python3 tools/voltpack.py apps/volt/art/ferry.json build/ferry.vrc`
   with the new paths. The packer bounds the gates, compresses and
   round-trips every band and enforces The Wire's 64,512-byte limit.
   Repeated motifs and restrained asphalt texture help fit. Keep the
   editable recipe and indexed images. The disk file is a build product.
5. Use `python3 tools/voltwire.py build build/ferry.vrc` for the course
   alone. `make volt-wire` builds and verifies the separate program and
   course archives for the shipped set. All use home VOLT. Use Add to Disk
   on the same disk for the game and its courses. Load Program by itself
   runs against its own temporary folder. Publishing is a separate step.
