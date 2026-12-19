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

## Ferry Point GT and the garage

Build one complete circuit first. The third supplied image sets the
palette, viewpoint, ferry, quay and racing line. The [video](https://www.youtube.com/watch?v=iXk3iOZpGK4)
at 5m54s and 7m05s shows how a painted braking cue, alternating kerbs
and tyre marks help a driver read a turn. Use original pixel art and
make the player's own tyres leave marks. See the [diary](../HOW-VOLT-WAS-BUILT.md)
and [art sources](../../apps/volt/art/README.md).

- [x] Define the garage, fifth circuit and VGA asset contract in §145.
- [x] Choose a car before a race, see its strengths and keep it on a
  retry. Check menu transitions on every adapter and drive each tune.
- [x] Follow the ferry past the dock, jump the main straight, brake
  into the eastern bend and clear the western dogleg. Check all five
  routes, launches, AI finishes and map boundaries.
- [x] See the selected model in motion on VGA and follow its tyre
  tracks. Check the viewport against the master across bank boundaries,
  verify cleanup and fit the game on all four disk sizes.
- [x] Ship Ferry Point as an optional .VRC beside any edition. Verify a
  program and a data-only archive with a common VOLT home for The Wire.
  Test a missing course, invalid input and cycling multiple downloads.
- [x] Record gameplay, compare guest frames with the previous build and
  run voltphysics, voltscroll, voltcga, volt640, voltherc and voltmega,
  budget-check and the full gate.

For each later circuit, define the route and its decision points, prove
the driveable map first, then author a themed scene against the same
coordinates. Review the moving viewport on each display before starting
the next course. The next two courses exercise this workflow below.


The [guest captures and results](../HOW-VOLT-WAS-BUILT.md#driving-ferry-point)
include all four adapters. All seven targeted rows and the four kernel
budgets passed. The full gate had 78 passes, one stack analysis finding
and five skips for missing C and PageDesk prerequisites. Distinguishing
the VGA portrait loop from the XT loop by name cleared the finding on
rerun without changing any of the four assembled programs.

## Two more independent courses

- [x] Build Afterhours V8 first. Check a complete lap through the freight
  district, light pools, moving headlights, jumps, turns and rail crossings.
  Ship NIGHT.VRC as a separate Wire archive.
- [x] Build Washout Rally on a second route. Follow the dry branch or ford
  the stream between sandstone cliffs. Check shared gates, slower crossings,
  off-road advantage and tire effects. Ship WASHOUT.VRC separately.
- [x] Install all three courses, select each and wrap to the four original
  tracks. Race on all adapters, check 360 KB fit, verify all archives,
  capture both courses in motion and repeat the affected checks.


See the [two-course results](../HOW-VOLT-WAS-BUILT.md#comparing-the-two-new-circuits)
for replay links, timing and disk checks.

## Race audio and replays

- [x] Map the seven course identities and the sound router. Define §145.2
  and measure the original disk and CGA segment.
- [x] Play the selected course's score on the title, car selection,
  pause and results screens. Keep its position through a race or demo.
- [x] Keep every score at 128 BPM. Give each car its own engine tone
  and a second voice under throttle. Check power, coasting, braking,
  impacts and silence at rest. Check M and S separately.
- [x] Check the 360 KB, 720 KB, 1.2 MB and 1.44 MB images and Wire archives.
- [x] Compare the seven songs with the Amiga menu reference. Bring the
  guitar and synth hooks into the opening bars and replace the noisy
  percussion with pitched drums.
- [x] Run voltphysics, voltscroll, voltcga, volt640, voltherc, voltmega,
  heapcheck, audio checks, budget-check and test-full.
- [x] Record the title, garage, race, pause and results for all seven
  courses. Check audiovisual timing, channel release and active XT
  simulation and presentation rates.

The [recordings and measurements](../HOW-VOLT-WAS-BUILT.md#recording-the-seven-races)
cover all seven circuits. Nine scoped checks passed. The full suite flagged
an unregistered Sound Blaster DMA ring. Recording the device lifetime
in `tests/pins.txt` cleared the rerun of `pins`. In total 79 checks passed
and five skipped for unavailable C and PageDesk prerequisites.

## Optional menu recordings

- [x] Play separate local recordings on the title and in car selection.
  Keep browsing on the same recording. Leave the course score available
  on pause, results and when either recording is unavailable.
- [x] Verify looping, both switches, changing screens, actual driver
  output and release before a race and on exit. Check the standard disks
  without recordings. Keep local music and recordings out of the archives.

See [the conversion and playback notes](../HOW-VOLT-WAS-BUILT.md#optional-menu-recordings).

## Sampled engines

- [x] Check §34.5.3, §145.2, the four package budgets and the recorder.
  The original color CGA build uses 64,143 bytes including BSS. The
  360 KB image uses 285 of 354 clusters.
- [x] Render power and overrun cycles for eight cars with Antonio-R1's
  generator. Regenerate twice and compare the shipped data byte for byte.
- [x] Drive the Sound Blaster from the race clock. Check shifts, braking,
  silence at rest, FM fallback, stream ownership and return to the menus.
- [x] Measure active XT play, check all four disk sizes and Wire archives,
  run the Volt and heap checks, kernel budgets and full suite. Record
  gameplay with guest PCM and FM together and verify the clips for the pull request.

## Brake drifting

- [x] Map the shared fixed step, key map, tyre marks, sound and HUD.
  Set the player controls and slide limits in §145.
- [x] Brake into a bend, carry speed past turn-in and straighten up or
  countersteer. Compare the same inputs with the original physics. Check
  normal grip, impacts, terrain, jumps, rockets and a player-driven lap.
- [x] Read the slide on all four displays. Check the HUD and VGA tyre
  marks, capture keyboard drives with sound, measure XT play, run the
  Volt rows, disk builds, budgets and full gate. Record the results in
  the [diary](../HOW-VOLT-WAS-BUILT.md).
