# Volt Rally artwork

Original generated title.png, OpenAI image generation, 2026-12-18.
Exact prompt follows.

> Panoramic ultra wide 3:1 pixel art arcade game title strip. Solid black background. Huge legible slanted block lettering VOLT RALLY in yellow and ivory on left half with red speed ხაზes, aggressive low wedge shaped original red armored rally car with chunky tires, roof mounted twin launch tubes, big white headlights and cyan glass drifting towards viewer in three quarter perspective on right half. Stylized electric cyan lightning. 1980s arcade cabinet logo art. Very bold clean shapes and black outlines, flat 6 colors only. Entire artwork including lettering centered vertically in middle 55 percent of canvas with pure black empty areas above and below. No other text or marks.

Run `python3 tools/volttitle.py` from the repository root with Pillow to
regenerate packed title rows. Run `python3 tools/voltart.py` for the vehicle
rotations and ground shadows. Run `python3 tools/voltworld.py` with Pillow
and NumPy for the map streams, gates, 8×8 tiles and adapter palettes.
The four circuits and the car designs are original pixel artwork. The build uses only the checked-in results.

## The garage

The original pixel drawings in `tools/voltgarage.py` are the source.
Run it with Python, NumPy and Pillow to regenerate the indexed garage
and car sheets, silhouette masks and extended palette. Each sheet row
is one car in garage order. The 16 columns face clockwise from east.
The XT portraits use a separate 1-bit material mask. The XT race keeps
the high-contrast coupe for all models. No image service or extracted
vehicle graphics are involved. The game settings are fictional.
