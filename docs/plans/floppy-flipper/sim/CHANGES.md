# What changed under sim/, for whoever reads these files

Newest first. An entry is here when something another reader depends on moved:
a table field, a constant, a region, the meaning of a layout key.

## 2026-12-22 - third pass (camera, roll, tap, bent orbits)

**No format changed.** `eh.table.json` and `eh.table.bin` keep their layout
and every field its meaning; the snapshot is the same 16 integers; no region
id, event number or key bit moved. What a reader must know:

### The table's CONTENT moved (rebuild anything derived from it)

- `ehlayout.py`, both layouts:
  - `orbits` rectangles end at line 350 (were 410): the straight lane. Below
    it the lane is the bend.
  - `orbit_feet` keeps its keys (`top`, `r`, `sweep`) and is now the lane's
    whole OUTER WALL below `top`: top 350, r 130, sweep 38 (was a short scoop:
    412, 60, 33). Still a one-way wire (the "oneway" patches `orbit foot
    left/right`).
  - **`orbit_flare` is gone; `orbit_inner` (degrees) replaces it**: the inner
    guide follows the bend's centre for that many degrees and stops.
  - `spinners` are at line 344 (were 410).
  - `wormholes["B"]` is at (88, 402) (was (226, 420)): it crossed the table.
  - `standups` 3 and 4 are at (56, 382) and (70, 370) (were (70, 404), (90, 394)).
  - `ramp_mouth` is (34, 20, 92) (was (18, 10, 48)): a wider, longer funnel.
- `ehart.py`: `foot_arc()` and `orbit_guide()` return the bend (more points);
  new helper `orbit_mouth(L, side)`; the orbit arrows sit at the mouths.
- Regions `FOOT_L` / `FOOT_R` (ids 31, 32, unchanged) are the inside of each
  bend, not a rectangle. `SPIN_*` and `ORBIT_*` follow the `orbits` rectangles.

### Physics constants (`ffsim.build_constants`)

- `FRIC_N` 5 -> 2 (the grip was a brake).
- `G_LANE` 0 -> 4, equal to `G`: the crutch is retired. The name and the
  branch in `forces` stay so nothing breaks; both can be deleted.
- **New: `W_SOFT` (0) and `ACC_UP2` (= `ACC_UP`)**. A held flipper gains
  `ACC_UP` a step while its rate is below `W_SOFT`, `ACC_UP2` above. With the
  shipped values that is the old single ramp. An engine that ignores them is
  correct.

### Physics behaviour

- **A flipper let go loses its upward rate at once**: in `flippers_move`, on a
  step with the key up, `if w > 0: w = 0` before `w -= ACC_DN`. (It used to
  coast up while the rate ran down.) This is the one line an engine port
  must add.

### Page only (`ffui.js`, `build_web.py`; nothing an engine reads)

- The camera is a new state machine (`CAM` has new keys; `moveCamera`).
- One sprite render per flipper pose (a pose's box used to take in the tip of
  the flipper opposite: the stray red light). `build_web.py` asserts every
  pose is one connected shape.
- Keys P R C L I B T are taken from the browser; on-screen toggle buttons;
  the canvas takes focus; a tap shorter than a refresh still gets one step.
