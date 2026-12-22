# What changed under sim/, for whoever reads these files

Newest first. An entry is here when something another reader depends on moved:
a table field, a constant, a region, the meaning of a layout key.

## 2026-12-22 - the camera is DEAD ZONE, and a display is shown with its frame (an engine must port both)

The owner's two decisions after playing the five cameras.

- **The ordinary camera is DEAD ZONE** (`camMode` 1; the page starts on it;
  the other four stay, keys 1 to 5). `sim/CAMERA.md` is the rule, line for
  line. Two things were added to that mode so it can be the game's camera:
  - a ball faster than the camera's 16 lines a frame and within `EDGE` of
    the edge it is heading for is chased at `CHASE` (it left the picture on
    24 frames of 30,000 without);
  - with no ball in play the view goes at `CHASE` to put the place the
    ball is, or will next appear, inside the zone (it crept at 2 lines a
    frame, and was not at the plunger when a locked ball was served).
- **A display is shown with its frame and two lines more**: `CLIP_ART` = 6
  lines above and below the dots, in `clipTarget`'s "already in view" test
  and in its `lo` and `hi`. `CLIPS-RULE.md` carries it as `ART`, with the
  numbers that moved (the hole's view now stops at 152, not 158).
- Checked (`web_check.js`): ball out of the view on 0 frames, 0 reversals,
  0 cuts in 30,000; every staged clip to its last frame; at worst 6 game
  frames of the hole's clip, 7 of a wormhole's and 10 of a lock's with no
  display whole in view, all while the camera moves.

## 2026-12-22 - the page says which settings are in use

The owner asked, to choose between the cameras. Nothing in the model, the
table or the rules moved.

- A panel under the picture names the camera (its number of five, its name
  and one line on what it does), the physics rate, the draw rate, free look
  and the collision map, each with its key.
- `1` to `5` pick a camera by number (K still steps to the next); a
  camera's name in the panel can be clicked.
- A change is named over the picture for two seconds.
- Camera 4, GOAL + LOCK, is the one the engine ports and the page starts on.

## 2026-12-22 - the slingshots' starbursts, props at a serve, the clips in the page (art REBUILT; three rules for the engine to port; the model did not change)

`ffsim.py`, `ffsim.js`, `eh.table.json` and `eh.table.bin` are as they were.

**Art (an engine must rebuild from it).**

- **The slingshots' starbursts moved and shrank** (`ehart.py sling_star`,
  `star_mask`, `STAR_RAY`, `STAR_CLEAR`): from each triangle's centroid, 7.1
  from the long face with rays 9 long, to its incentre, 9.7 from every face,
  with rays 7.5 long. At rest no pixel of the bumper-gradient run is on the
  rubber or touches it (`props.py` asserts a pixel of floor between, both
  slingshots). All three plates changed, inside the two triangles only
  (VGA 205 + 215 pixels; CGA 66 + 77; Hercules 155 + 152).
- **`sling0`, `sling1`, pose `kick`**: one starburst, the plate's own pixels
  lit white; the band's bulge is the same shape, and what it drags outward
  is the plastic's floor (`props.py unstarred`). Before, the pose drew a
  larger starburst of its own AND the bulge dragged a copy of the plate's
  ray tips 3 pixels out. The boxes are as they were (40 x 29).
- **Every Hercules pose strip of a pixel prop changed** (`slingN`, `bumperN`,
  `spinnerN`, `plunger`, `kick`, `hole`, `scoopN`, `moonN`): `props.py
  master` wrote the palette's 0-255 into a master that is 0-1, so every
  pixel a pose changed came out WHITE on that card - a bulged band was a
  white lens beside the band at rest, a pulled plunger a white block, the
  moon a white disc, the spinner's five poses nearly one. Now the poses are
  dithered like the plate, and a band that bulges moves in the wall map too
  (`bulge_m`). Boxes and byte counts are as they were. `left_inlane-herc.png`
  differs by the plate under it. No CGA strip but the slingshots' changed.
- `ehcollide.render_plate`'s cache (`eh.plate.npz`) is now keyed on
  `ehart.py` as well as the layout: it served the old plate after the art
  changed.

**`props.json` (values; two additions to what a record can say).**

- **The jackpot lamp**: `light` is `["flash", 52, "EV_JACKPOT", "any",
  ["blink", "fast", ["want_jackpot", "nz", 0], null]]`. NEW SHAPE: a `flash`
  rule may carry a fifth element, the rule the lamp follows while it is not
  flashing, and its ARG may be `"any"`. 52 frames is a second and a half.
  The engine has this flash as its own (FLIPPER-SPEC 28); `tools/fftable.py
  prop_list` can now hold it to the record.
- **`spinnerN.state`**: "face while spin_v[N] is 0", then as before. **A
  rule for the engine's `FFJK_SPIN`**: the model keeps `spin_a` where the
  spinner stopped, through a drain and a serve, so a spinner stood edge-on
  or on its back from the start of a ball until next struck.

**The page (`ffui.js`).**

- **Clips**: the seven play on both displays, and the camera frames a
  display for one. `CLIPS-RULE.md` is the rule, for the engine to port; it
  lists what FLIPPER-SPEC 15 and 30 do differently.
- **`Game.forget()`**: everything kept as "the step it happened" is dropped
  in one place, by `restart()` and by `steps()` if the model's clock is ever
  behind the one last seen.
- **The Shift keys**: with both down, Windows sends no key-up for the first
  let go, and the page held that flipper up until the same Shift was pressed
  again. Keys are now held by code, and any key event that says no Shift is
  down drops both. Browser only.
- A message's three seconds do not run while a clip covers the display.
- `build_web.py pack()` keeps a chain of matches (the same format, read by
  the same `unlz`): flipper.html is 283,159 bytes with the clips in, was
  304,566 without them.

**Checked.** `checks.py` ALL HARD CHECKS PASS; `trace_check.js` identical
over 60,000 steps; `web_check.js` no exception, 0 lamp disagreements, 0
reversals, and two new standing blocks: every prop, lamp and the moon AS
DRAWN against the records and the model's state over 90,000 frames with 3
games played out, 23 restarts and 127 serves (630,000 poses, 123,860 drawn
lamps; none wrong - and it goes red with the restart's fix taken out, or
the spinner's); and every clip, in that autoplay and staged from every
seventh camera line (199 captures). Not checked: the Hercules poses on a
Hercules, and the page's keys on a Windows keyboard (the lost key-up was
made with synthetic events in Chromium).

## 2026-12-22 - the holds are their clips' length, and the play clocks stop in a hold (the engine must port the second)

The owner's decision: a hold lasts as long as its clip.

- **`HOLE_HOLD` is `tim(420)`** (3.0 s: 420, 360, 300 steps at 140, 120, 100
  a second), was `tim(210)`. **`WORM_HOLD` is `tim(350)`** (2.5 s: 350, 300,
  250 steps), was `tim(100)`. Constants only: an engine that reads them from
  the table file follows.
- **`rules` no longer counts `mode_t`, `save_t` or `skill_t` down on a step
  whose state is `ST_HOLE` or `ST_WORM`** (the state as `rules` finds it,
  after the step's physics). `tilt_m` still counts. **This is a change of
  rule: an engine that ported `rules` before it will leave the trace** at
  the first hold inside a mode, a ball save or a skill shot.
- **The wormhole's clip is 30 frames (2.5 s), was 36**: `clips/ffclips.py`
  drops the first six frames of the tunnel; every frame kept is as it was.
  `blackhol` is 36 frames, 3.0 s, unchanged.
- **`ffui.js restart()` clears `evAt` and every prop's `at`.** A new game's
  step clock starts at 0, and an event time kept from the last game made
  "N steps since the event" negative, so a bumper's lamp stayed lit and a
  stand-up's dark until next struck. `web_check.js` reached a second game
  for the first time with the longer holds and reported it (16,383 lamp
  disagreements; 0 after). **An engine with a new-game key should look for
  the same.**
- Checked: `checks.py` ALL HARD CHECKS PASS (330 minutes of autoplay, stuck
  0, tunnel 0, escape 0; the shot windows are as they were, the autoplay's
  counts move because games run differently); `trace_check.js` identical
  over 60,000 steps; `web_check.js` no exception, 0 lamp disagreements, 0
  reversals.

## 2026-12-22 - `FBOX_FIT` is ON (both sides carry it)

- **`FBOX_FIT` = 1** in `ffsim.py`'s constants, and so in the page and in the
  table file (`tools/fftable.py` writes the model's constants). The engine
  reads the constant and builds either box (FLIPPER-SPEC 25).
- **No result moved.** `checks.py` with it on writes a `checks.txt` that
  differs from the one before in the constants line and nowhere else;
  `trace_check.js` is identical over 60,000 steps; `web_check.js` has no
  exception and 0 lamp disagreements. On the engine the step trace matched
  over 60,000 steps a card on all three cards with the switch on both sides.
- `CAP_SCALE` stays 0 and `tools/fftable.py` still refuses a table with it on.

## 2026-12-22 - seventh pass, item 1: NEW EVENT `EV_JACKPOT` = 39 (the engine must port this)

- **`EV_JACKPOT` is event number 39**, added at the END: no existing number
  moved (`EV_BALL_END` is still 38; the event table is one entry longer).
- `rules`, in the `EV_HOLE` branch, emits it in two places and nowhere else:
  1. **`emit(EV_JACKPOT, 2)` immediately after `emit(EV_SINGULARITY)`** (the
     third lock: the 100,000).
  2. **`emit(EV_JACKPOT, 1)` right after `add += 10000`** in the
     `elif S.mode == 2` arm (Gravity Shift running, no lock lit, hole not
     open: the hole is that mode's jackpot).
- The argument is which: 1 the Gravity Shift hole, 2 the Singularity. Both
  are made with the ball held in the hole.
- Nothing else changed: no score, state word, position or velocity. The trace's
  16 snapshot integers are identical step for step; its event lists gain the
  new event where it fires.
- `apps/flipper/music/sfx.map` has the row `EV_JACKPOT 39 jackpot 0
  sting=sjackpot` (the effect's own priority, 6, is the top band).

## 2026-12-22 - eighth pass: props VALUES changed, the record's shape did not; the model did not change

- **`light` rules are now the page's lamp logic** (derived from `ffui.js`
  `lampStates()` and `objective()`, not from names) and the page draws its
  lamps from them; `web_check.js` runs both over 30,000 frames and fails on a
  disagreement. One blink rate (`"fast"`: 23 steps on, 23 off). The wanted
  lamps use derived names defined in `props.json` `derived_states` (`obj`,
  `want_lane`, `want_arrows`, `want_ramp`, `want_jackpot`, `want_bumpers`,
  `want_standups`, `want_lock`, `want_mode`, `hit_bumper_N`,
  `hit_standup_N`, `always`). The engine's overrides of FLIPPER-SPEC 16.3 are
  all in the records now.
- **The card plates show every lamp OFF** (`eh-cga-plate.png`,
  `eh-herc-plate.png`), and pose 0 of every record equals the plate on every
  card: `props.py` asserts it a record a card.
- **Two lamps moved (art only; no collision, region or trigger moved)**: the
  ramp arrow is 50 units down the ramp's axis and 14 pixels left (box 192..216 x 373..391), clear of the upper flipper's
  sweep; shoot-again is below the lower flippers, radius 5 (box 136..160 x 577..589). `props.py`
  asserts neither meets a flipper's swept box and lists what still does.
- `scoopN.state` names the model's own test (region FOOT_L/R and vy > 0); no
  event is proposed.
- Poses redrawn: `hole` open (a white ring inside a dark one), `moonN` hit
  (dark disc, white rim). `bumperN-vga.png` and `scoopN-vga.png` are no longer
  written (`vga` is "lamp" / "none").
- Page only: stand-up lamps are dark (not flickering) while just hit, and the
  inlane flash is 52 steps (13 frames), to match the records.

## 2026-12-22 - seventh pass, item 3: `art/props/` CHANGED SHAPE (an engine reading props.json must follow)

- **Lamp records: `events` and `blink` are gone; `light` replaces them**, a
  rule the engine can carry: `["steady", TEST]`, `["blink", "slow"|"fast",
  TEST, ELSE]` (slow 12 frames on / 12 off, fast 6 / 6; ELSE a TEST or null)
  or `["flash", FRAMES, EVENT, ARG]`. A TEST is `[state word of ffsim.Sim,
  "ge"|"eq"|"bit"|"nz"|"z", value]`. Three derived names are defined in
  `props.json`'s `derived_states`.
- **`bumperN`: `vga` is now `"lamp"`** with `lamp` naming its flash lamp
  record; there is no `bumperN-vga.png` any more. Its struck pose is a whole
  lit cap. **`scoopN`: `vga` is `"none"`** (CGA and Hercules only).
- `slingN`: box is 40 x 29 (was 32 x 29): the kick pose lights the starburst.
- `spinnerN`: five poses `face, threeq, edge, back, blur` (were four).
- `plunger`: three poses `rest, half, full` (were two).
- `moonN`: three poses `away, here, hit`.
- New records: `kick` (the kickback's chevron: `armed, fired`, on
  `EV_KICKBACK`) and `hole` (`shut, open`, with a `light` rule).
- Every `-cga.png` / `-herc.png` strip has empty display glass behind it now,
  like the plates.

## 2026-12-22 - seventh pass, items 2 and 4

- **Three new constants, all inert**: `FBOX_FIT` 0, `FBOX_PAD` 5632,
  `CAP_SCALE` 0. With the two switches at 0 the model is the one ported: the
  trace's snapshots are identical. They are the cheaper-strike proposals of
  FLIPPER-SPEC 12.5 built to be measured (`STEP-COST.md`, section 3); an
  engine need not carry them until one is turned on.
  - `FBOX_FIT` = 1: `flipper_hit`'s box test uses each flipper's own box
    (`bx0 bx1 by0 by1`, relative to the pivot, computed at load: the pivot
    and the tip at every fourth angle unit of the swing, plus `FBOX_PAD`).
  - `CAP_SCALE` = 1: in the stroke's cap, the first pass over the cap sets
    `v = tdiv(v * cap, m)` for both axes (toward zero) and stops.
- **Plates**: `art/eh-cga-plate.png` and `art/eh-herc-plate.png` now have
  EMPTY display glass (every dot off), like `eh-vga-plate.png` (whose glass
  is the single index 80). `ehart.cga()` / `ehart.hercules()` take
  `leds=False` for it. `eh-cga.png`, `eh-herc.png` are unchanged.

## 2026-12-22 - sixth pass (props for the engine) - THE MODEL DID NOT CHANGE

No constant, state word, event, material or region was added, removed or
renamed; the 60,000-step trace is byte-identical; the palette is unchanged
(144 of 160, no new index).

- New tool `sim/props.py` writes `art/props/`: `props.json` (62 records: every
  lamp, and the pixel props - 2 slingshots, 3 bumpers, 2 spinners, the
  plunger, 2 scoop ends, the moon at its 8 places), a strip a prop a card
  (`<id>-vga.png` for pixel props only, `<id>-cga.png`, `<id>-herc.png`),
  `CONTACT.png`, `CONTACT-cga.png`, `CONTACT-herc.png` and `PROPS.md`.
- A record: `id`, `kind`, `x y w h` (world pixels; x and w multiples of 8),
  `herc` (the same box at 640 x 936; x and w multiples of 16), `poses`
  (names, left to right in the strip), `class`, `vga` ("palette" with
  `indices` and `rgb`, "poses", or "sprite"), `events` and/or `state`,
  `bytes` a card. A pose is the plate with the prop in that pose over the box.
- The page draws slingshots, bumpers, spinners and the plunger from these
  records and strips (`DATA.props`, `Game.drawProps`). Lamps were already
  drawn from ehart's lamp table, which is what the records carry.

## 2026-12-22 - fifth pass (step-rate study, plates) - NOTHING AT 140 Hz CHANGED

`build_constants(140)` returns exactly the same dictionary as before and the
60,000-step trace is byte-identical. No constant, state word, event, material
or region was added, removed or renamed.

- `ffsim.build_constants(rate)`: four values that were plain numbers are now
  functions of the rate - `DRAG_SH` (11 at 140 and 105, 10 at 70), `FRIC_N`
  (2 / 3 / 4), `SPIN_DECAY` (6 / 6 / 5), `CAP_K1`, `CAP_K2` (58, 141 at 140;
  scaled like a speed). An engine built for 140 sees no difference.
- New art files: `art/eh-cga-plate.png` (320 x 600, 2 bits) and
  `art/eh-herc-plate.png` (640 x 936, 1 bit): each card's plate WITHOUT
  sprites and with blank displays, the reductions of `eh-vga-plate.png`.
  `eh-cga.png`, `eh-herc.png` and the views are byte-for-byte what they were.
- New: `sim/rate_study.py` (measures the table at any rate) and
  `sim/STEP-COST.md` (the study: 70 and 105 Hz, and a ranked list of what a
  step need not do).
- Page only: `DATA.K70`, `Game.setRate(140 | 70)`, key H and a button.

**The rule from here on**: every constant, state word, event, material or
region added, removed or renamed gets its line in this file in the same edit.

## 2026-12-22 - fourth pass (flipper range, lane assist, cameras, art)

**No format changed**: `eh.table.json` / `eh.table.bin` keep their layout and
every field its meaning; the snapshot is the same 16 integers; no region id,
event number or key bit moved. **But `ffsim.py` has new physics an engine port
must add**, all of it in the two flipper routines:

### 1. A stroke's speed cap (new state: `fcap[3]`, one word a flipper, 0 = none)

- `flipper_hit(i)`, right after `u` and `wv` are computed (past the box test,
  before the hit test): **if `fd[i] > 0` and `fcap[i] == 0` and `CAP0 != 0`**,
  set `uu = max(u, 0)` and
  `fcap[i] = CAP0 + (uu*CAP_K1 >> 8)` when `uu <= CAP_U1`, else
  `CAP0 + (CAP_U1*CAP_K1 >> 8) + ((uu - CAP_U1)*CAP_K2 >> 8)`.
- `flipper_hit(i)`, in the `vn < 0` branch after the grip lines: **if
  `fd[i] > 0` and `fcap[i] != 0`**, while `fcap[i] < VMAX` and the ball's speed
  measure `m` (the same max + 3/8 min that `clamp` uses) is above `fcap[i]`,
  take 1/8 off `vx` and `vy` (`v -= shr(v, 3)`).
- `flippers_move`: after `fd[i] = p - p0`, **if `p <= p0` then `fcap[i] = 0`**.
- `flippers_move`, key held, after the `W_UP` limit: **if `fcap[i] != 0` and
  `WCAP_K != 0`**: `wl = max(WCAP_MIN, fcap[i]*WCAP_K >> 10)`; `w = min(w, wl)`.
  A capped stroke is a slow stroke.
- New constants: `CAP0` 230, `CAP_U1` 2048, `CAP_K1` 58, `CAP_K2` 141,
  `WCAP_K` 17, `WCAP_MIN` 4. `CAP0 = 0` switches all of it off and gives the
  third pass's flipper exactly. `fcap` is not in the snapshot.

### 2. `G_LANE` 4 -> 1

The branch in `forces` is live again: a ball RISING in an orbit lane gets
`G_LANE`, anything else `G`.

### 3. Table content (rebuild anything derived)

- `standups` 3 and 4 are at (240, 124) and (254, 108) (were (56, 382), (70, 370)).
- Art only: the ramp's mouth (no brass line; posts, a shadow, a bed that fades
  to deck) and new palette-cycle pixels in the lower table - all on indices of
  cycles that already exist (see `art/PALETTE.md`); 144 of 160 as before. The
  raw art files and the plate changed; collision did not, apart from the two
  stand-ups.
- New art file `art/eh-cycle-base.gif` (the BASE framing with the cycles turning).

### 4. Page only (`ffui.js`, `build_web.py`)

- Five cameras, key K or the button; `Game.camMode` survives a restart.
  `FFUI.CAM_MODES` names them. The third pass's is mode 4 and the default.
- The soft-start trial (key T) is gone; `W_SOFT` / `ACC_UP2` stay inert.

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
