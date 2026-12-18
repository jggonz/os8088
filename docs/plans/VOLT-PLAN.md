# Volt Rally

[Contract §145](../../SPEC.md#145-volt-rally--fullscreen-combat-racing-appsvolt)
· [Build diary](../HOW-VOLT-WAS-BUILT.md)

- [x] Set up the worktree and define the four display choices.
- [x] Build and pack all four packages including the 360 KB disk.
- [x] Race on both circuits with three rivals and limited rockets. Check
  steering, firing, a finish and restart.
- [x] Capture each adapter, check return to the desktop and record XT timing.

## Scrolling circuits

- [x] Replace the static tracks with four selectable levels and distinct
  scenery. Verify route order, surface flags, launch pads and demo finishes.
- [x] Follow the driver in both axes. Check wrap at bank boundaries and
  restore the desktop. Count active frames and physics steps separately.
- [x] Show jumping, traffic and new courses in guest captures for each
  adapter. Compare against the first PR revision.

## Camera pacing

- [x] Sample VGA car motion between physics steps and check the camera
  against independent 60 Hz captures on Pine Pass.
- [x] Scroll XT banks by scanline pairs, reduce HUD work and check
  dirty strips against a full repaint, including wrap and page flips.
- [x] Compare presentation and simulation rates and refresh the PR captures.

- [x] Measure byte scrolling on the 5150 and verify two-pixel alignment,
  both packed course buffers, and the full-detail fallback.

## Color CGA car motion

- [x] Check one-pixel movement on both axes, including odd scanlines,
  overlapping sprites, and restoration of both cached courses.
- [x] Compare 60 Hz Pine Pass captures and presentation rates on the 5150.

## Color CGA palettes

- [x] Match the VGA player and launch-pad colors where possible, and
  verify in-game palette switching and the original colors on MartyPC.
