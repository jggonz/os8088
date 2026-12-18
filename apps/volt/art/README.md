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

## Authoring a course

1. Start with a clockwise loop in `tools/voltworld.py`. Place the finish
   at (320,112) on an eastbound straight and give a jump room to land
   before the next gate. Add the corresponding ramps, then run
   `python3 tools/voltworld.py /tmp/course` to see all adapter cuts.
   The 8×8 dictionary has separate hard limits for road, jump and verge.
   A new course needs a title entry, cycling limit and test coverage.
2. Build the scene in the same 768×512 world. Ferry Point uses Dock Run's
   tile vocabulary on XT. Its VGA counterpart in `tools/voltferry.py`
   projects each pixel onto a rounded version of the route. Signed distance
   locates road, curbs, planks and water. Arc length spaces the dashes
   around bends. Place landmarks on a separate pass with the road painted
   last. Check them through a moving 320×192 viewport. A large object can
   dominate the whole map and barely appear during a lap.
3. Run `python3 tools/voltgarage.py` then `python3 tools/voltferry.py`.
   Indices 0–63 are the existing palette, 64–115 the garage and 116–191
   the coast. The last four are cycling reflections. Keep indexed PNGs
   and their generators together. No generated-image prompt applies to
   these hand-coded drawings. The supplied pictures informed the design.
4. `tools/voltpack.py` cuts the checked-in masters without re-quantizing.
   Each half of the course is one compressed PART. A 64-line window is
   49,152 bytes. Keep the selectors and `ferry_view` separate from
   `vr_cells`, which still drives grip, collision and the title preview.
   Future scenic courses should swap the selected pair before FSX.
   The owner has only eight claims and the canvas already uses one.
5. Build with `make voltdisk`. Check the smallest disk, demo finishes,
   boundary strips, palette, car contrast and cleanup with the Volt rows
   in the [plan](../../../docs/plans/VOLT-PLAN.md). Keep the GIFs on
   the same build as the screenshots.
