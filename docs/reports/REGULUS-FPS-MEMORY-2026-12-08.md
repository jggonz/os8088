# Regulus Run: what a Wire Arena on-foot mode would take in RAM and on the disk

**A measurement and design study, not a description.** Taken 2026-12-08 on
`5bdeedf36` (the Regulus branch, `RR_ABI` 82), in a Linux container, by
building `make wirearena regulus regulusdisk` into a private tree and
measuring the built images on the host: the NASM listings split by source
file and section, NASM symbol maps for every bss variable, and every piece
packed again with `tools/os88lz.py`, the packer the kernel's decoder copies.
**No emulator was run**: every wait below is PREDICTED from the owner's
~400 ms an `int 13h` call and a measured decode rate, and calibrated
against the doors REGULUS-SPEC 2.3 and 7.4 measured. True of that tree; not
maintained.

It answers the owner's Q8 (docs/plans/completed/REGULUS-OPEN-QUESTIONS.md), 2026-12-08:
*"Set an agent to do a study on what our version of wire arena (aka no
network, multiplier, desktop interface) would take in ram. FPS is still a
'maybe' - but my guess is we're going to need to free and reload that
'everything part' - or the 'half of everything part' at least. Wire Arena
may be 60k on disk with some amount of that not applying to us, but its not
60k in ram."*

## The short answer

- **Wire Arena today is 59,746 bytes on the disk and about 127-132KB in
  RAM** (MEASURED): the program's image 38,143 + its bss 16,570, the
  renderer part 62,874 (33,135 of it zero-filled working buffers the file
  does not store), the figures' keyframes 9,856, and one arena at a time
  (1.5-4.4KB). The owner's guess is right: it is over twice its disk size.
- **About 27% of the file is what we would drop**: the network (11.3KB of
  image), the desktop setup window (5.5KB), the parts loader (3.5KB, the
  spine has its own) and capture-the-flag and the team modes (2.8KB). What we
  would keep is the renderer, the keyframes, the simulation, the bots, the
  weapons and the HUD.
- **"Our version" is about 99-121KB of RAM and 45-61KB packed on the disk**
  (ranges built from measured pieces, section 3). Most of the RAM is the
  renderer part, and most of THAT is working buffers sized for 80 columns.
- **Wire Arena draws in TEXT mode, Regulus in graphics.** Taken as it is,
  the renderer costs 0 bytes per adapter: the on-foot mode would set a text
  mode (40 or 80 columns) inside Regulus's bracket. A graphics port that
  keeps the cell renderer and draws each changed cell as a glyph is about
  0.4-0.9KB a build, but its present is about 13 times a text cell's, which
  is predicted to take 40-column play from 19-26 fps to roughly 6-11 fps on
  a 5150's CGA. That is the biggest open question (section 6).
- **RAM fit** (today 300KB of the 454KB ceiling; about 365KB forecast at the
  plan's end without this mode):

  | option | extra RAM | at the plan's end | going in | coming back |
  |---|---:|---|---|---|
  | (a) its own slots, nothing freed | +99-121KB | 464-486KB: **over** by 10-32KB (fits today: 399-421KB) | ~1 s (one level read) | 1.5-2.5 s (a door, no read) |
  | (b-) the renderer part over FLT's and R3D's slots, the rest its own | +44-57KB | 409-422KB: fits, 32-45KB spare | 2-3 s | 4-7.5 s (12 s worst, on a machine whose R3D is a delta) |
  | **(b) "half of everything": the space half freed** | +0-5KB | 365-370KB: fits, 84-89KB spare | 3.3-5.6 s | 7-12 s |
  | (c) all of it freed | 0 | 365KB | 3.3-5.6 s | 12-23 s |

  (a) is the simplest and runs today, but it does not survive the plan's
  forecast. (b) is the owner's guess and it works: the space half (FLT, R3D,
  NAV, SCR, the panel text) is idle on foot and its slots hold the whole
  mode. Its price is the wait coming back. (c) frees twice what the mode
  needs and costs a full reload, so it buys nothing over (b).
- **Disk fit**: 194 of 354 clusters used today. The rest of the plan is
  forecast at 85-105KB packed and the player's files at 10-20KB, which
  leaves 35-65 clusters. The mode needs 45-61. **It fits only if the plan
  stays near the lean end of its forecast.** Middle estimates leave a few
  clusters short. Levers that close it are in section 5.

## 1. What Wire Arena is made of (MEASURED)

`WIRERENA.O88` (SPEC.md 128) is a primary program and 10 parts. The parts are
the renderer, the poses and one per arena. Its file is LZB-packed (the
package's choice); Regulus's parts are LZ4. So every piece below is given
both as it ships and as Regulus would ship it (`os88lz`, LZ4, with the
near-call filter where it is shorter).

### 1.1 The program (`wirearena.bin`: image 38,143 bytes, bss 16,570)

The image is split by the listing: each byte goes to the source file and
`; ---` section it came from. The bss is split by the symbol map, each
variable up to the next.

| piece | image | LZ4 | its bss | what it is | for us |
|---|---:|---:|---:|---|---|
| network: `walink.inc`, `os88udp.inc`, `os88cable.inc`, `os88raw.inc` | 11,297 | 9,730 | 2,236 | the link window, the lobby, SNAP/EVENT bodies, the serial lease, UDP and raw Ethernet | **dropped** |
| desktop setup window: `wasetup.inc`, `os88ui.inc`, `os88line.inc`, `os88kbd.inc` | 5,451 | 4,778 | 118 | the drop-downs, the address and nick fields, the Rotation window, the About card | **dropped** (Regulus's own screens choose a mission) |
| parts loader and SDK glue: `os88partsbody.inc`, its macros, `os88pit.inc` | 3,453 | 2,791 | 92 | reading and unpacking the parts, the PIT clock | **replaced** by the spine's `op_into` and the bracket's rate hook |
| capture the flag, teams, king of the hill: `wactf.inc` | 2,840 | 2,424 | 53 | the modes beyond free-for-all | **dropped** (a mission has its own goals) |
| weapons, rockets, pickups | 2,966 | 4,652 (with the HUD's overlay) | in the 10.7KB below | six weapons, rockets and grenades, pickups | reused |
| the HUD and its overlay | 2,726 | (577 the row alone) | | the weapon's cells, the heart, the HUD row | reused (its text row; Regulus's VID cannot draw into a text mode) |
| bots and routes | 2,657 | 2,453 | 3,308 | seeing, facing, shooting, the route graph, the sight grid | reused as the mission's enemies |
| simulation: the 30 Hz tick, heights, lifts | 2,105 | 1,965 | (10,723 with the weapons, HUD and player: the floor's box tables 7,272 of it) | movement, jumping, floors | reused |
| tables: the sine (`wasin.inc`), arenagen's constants | 1,437 | 1,352 | | | reused |
| the renderer part's glue (`wafb.inc`, the far calls) | 1,403 | 1,356 | | the frame block both halves share | reused |
| the bracket | 809 | 787 | | the text mode, the attribute tables, the loop | **rewritten** as a Regulus module's verbs (about the same size) |
| input | 453 | 437 | | `OSAPI_KEY_MAP`, `OSAPI_MOUSE_REL`, `int 16h` | reused (section 6, item 4: the mouse on kern_mega) |
| the meter (F10) | 406 | 389 | 40 | frames a second | optional |
| other | 140 | 113 | | | |
| **total** | **38,143** | **31,918** | **16,570** | | |

**What we keep of the program: 14,696 bytes of image, 13,255 LZ4-packed**
(MEASURED: the kept pieces concatenated and packed; 12,021 as LZB), and
**14,031 bytes of bss** (16,570 less the network's, the setup's, the
loader's, the meter's and the modes'). The ten `OSAPI_SND_TONE` calls become
SND cues (REGULUS-SPEC 14). `OSAPI_SND_TONE` is refused in a real-mode
bracket in any case (REGULUS-SPEC 6.3).

### 1.2 The renderer part (`wrpart.bin`: 62,874 bytes, one segment)

| piece | bytes | what |
|---|---:|---|
| the frame: walls, edges, the BSP walk (`wrender.inc` *the frame*, *the column loops*) | 3,551 | |
| floor lines, the floor grid | 3,368 | |
| figures (the limbs, 2x2 sub-cells) | 2,476 | |
| spans and the flat span's passes | 2,845 | |
| pickups, rockets, explosions, the overlay, the crosshair | 1,493 | |
| **present** (only the changed cells, to text memory) | **119** | the only adapter-facing code |
| low boxes and flights (`wrlow.inc`) | 3,232 | |
| unrolled loops from macros | 5,650 | |
| the verbs, the header, the frame block | 2,453 | |
| tables: the hot keyframes, the bounds (`watab.inc`, `wrtab.inc`) | 4,552 | |
| **image** | **29,739** | **19,672 LZ4** (17,402 LZB; 17,407 as shipped) |
| bss: four cell buffers (stamp, current, two lists), 3,840 each at 80 columns | 15,360 | 7,680 at 40 columns only |
| bss: the 1/z table `wa_rcp` (built at INIT) | 5,764 | |
| bss: a figure's sub-pixels `wa_fbuf`, the arena's working tables (BSP, PVS, vertices, corners), the span and line queues | 12,011 | |
| **bss** | **33,135** | zeros: not in the file (`OP_ZFILL`) |
| **the part in RAM** | **62,874** | 55,194 if only 40 columns are ever drawn |

The renderer is the 64KB segment's worth of the mode, and it is 62,874 bytes
of the 65,024 a part may hold.

### 1.3 Data parts

| part | raw | LZ4 | as shipped (LZB) |
|---|---:|---:|---:|
| the poses (`wapose`: every keyframe but the hot ones, delta-coded) | 9,856 | 2,765 | 2,228 |
| arena 0..7, one each | 1,492-4,353 (avg 3,118) | 890-2,966 (avg 1,861) | 711-2,440 |
| all eight arenas | 24,940 | 14,887 | 12,049 |

### 1.4 Wire Arena in RAM, whole (MEASURED from the above)

38,143 + 16,570 + 62,874 + 9,856 = **127,443 bytes**, plus the arena being
loaded (at most 4,353, dropped once copied into the renderer's tables):
**127-132KB**. The file is 59,746 bytes. Of the file, about 43.6KB (the
renderer, poses, arenas and the kept program, as LZB) is what "our version"
would also carry. The other ~16KB is network, setup, the loader and the
team modes.

## 2. Our version, piece by piece

The mode runs inside Regulus's bracket, entered from a planet, station or
other POI at a door, as a Regulus module: a header and verbs (REGULUS-SPEC
4), loaded by the module manager into slots (REGULUS-SPEC 7), with STATE
(the run) kept as it is.

| Wire Arena piece | verdict | Regulus piece / why |
|---|---|---|
| renderer part (walls, floors, figures, present) | **reused as is** in text mode; **rewritten present** in graphics (2.1) | no Regulus equivalent: R3D draws wireframe ships in space, not rooms |
| poses (keyframes) | reused; new enemy kinds would add keyframes | |
| arenas (arenagen's parts) | reused as the LEVEL format; missions need their own levels | `tools/arenagen.py` already builds them |
| simulation, heights, lifts | reused | FLT is space flight, not walking |
| bots, routes | reused as enemies | |
| weapons, rockets, pickups | reused; numbers re-balanced for missions | the ship's weapons table is not the on-foot one |
| HUD row and overlay | reused in text mode | VID draws only into Regulus's graphics modes |
| input (`KEY_MAP`, `MOUSE_REL`) | reused | the spine's input word is the ship's |
| sound (`OSAPI_SND_TONE`) | **replaced** | SND's cues (REGULUS-SPEC 14) |
| clock (`pit_now`, a fixed 30 Hz tick) | **replaced** or kept (61 bytes) | the bracket's rate hook counts 36.41 Hz periods (REGULUS-SPEC 6.1) |
| the bracket, the mode set | **rewritten** as verbs | the spine owns the bracket and `OSAPI_FSX_MODE` |
| parts loader | **replaced** | the spine's `op_into` and slots |
| arena fetch inside the bracket (`wa_loadin`) | **replaced** | nothing reads the disk inside Regulus's bracket (REGULUS-SPEC 7.4): a level is read at the door |
| network, lobby, link window | **dropped** | |
| desktop setup window, About card | **dropped** | Regulus's own screens |
| capture the flag, team deathmatch, king of the hill, rotation | **dropped** | a mission's own objectives (new code) |
| the meter, the benches | optional (debug) | |
| COMPOSE, TABLES' glyphs, VID's HUD | not used in text mode | idle while on foot |

### 2.1 The adapters

**Wire Arena draws in text modes**: 40x25 or 80x25 colour text on CGA, EGA
and VGA, 80x25 on a Hercules or MDA (SPEC.md 128.2). **Regulus draws in
graphics**: CGA 320x200 four colours, mode 0Dh (EGA/VGA, planar 16 colours)
and Hercules 720x348 (REGULUS-SPEC 8). There are two ways to put the arena
on Regulus's screens:

| way | bytes per adapter | speed (PREDICTED for a 5150) | look |
|---|---|---|---|
| **T. Text mode, as Wire Arena does** (the bracket sets `FSXM_TEXT40` or `FSXM_TEXT80` for the mission and Regulus's mode again after it) | **0**: one 119-byte present and the two attribute tables serve every adapter | as Wire Arena: 19-26 fps at 40 columns (MULTIPLAYER-FPS-PLAN's P bench), a changed cell 68-71 clk to present | Wire Arena's own: line and block glyphs on black, a text HUD row |
| **G. Graphics, the cell renderer kept, each changed cell drawn as a glyph into the framebuffer** | about 0.4-0.9KB a build: a present (200-400 bytes), a glyph set for the ~24 view glyphs (192 bytes at 8x8; 336 at 9x14 for Hercules), a colour-to-ink table (CGA: 32-128 bytes) | a cell costs ~700-900 clk on CGA (8 rows of a word at Set 148's ~86 clk), ~13x a text cell. 300-600 changed cells are 0.2-0.54M clk a frame: **~6-11 fps** at 40 columns. Hercules at 80 columns of 9x14 cells is worse; 40 columns of 16x14 cells is ~1,200 clk a cell | Wire Arena's grid drawn in Regulus's pixels, the HUD in Regulus's glyphs. CGA has 4 inks for Wire Arena's 11 attributes; Hercules has no intensity |

Three G builds ship as about 1.5-2.5KB raw, 1-2KB packed with REGULUS-SPEC
7.5's deltas. One build is resident (~0.5-0.9KB). **A rewrite that drew
walls as true lines** (R3D's way) is not costed here. It would be a new
renderer, and the 3D measured on a 5150 runs at about 10.8 fps at best
(MULTIPLAYER-FPS-PLAN 1).

### 2.2 The RAM figure, and how it was derived

| piece | low | high | basis |
|---|---:|---:|---|
| the module's image: the kept program | 14,696 | 14,696 | MEASURED (1.1) |
| + mission rules, the verbs, the level and run glue | +2,000 | +5,000 | ESTIMATED: the bracket it replaces is 809; objectives, an exit, loot into the hold |
| the module's bss | 14,031 | 16,000 | MEASURED, + up to 2KB of mission state |
| the renderer part | 55,194 | 62,874 | MEASURED; low = 40 columns only, high = 80 (a Hercules) |
| the poses | 9,856 | 14,856 | MEASURED; high = one new enemy kind's keyframes (ESTIMATED) |
| one level | 1,492 | 4,353 | MEASURED: the smallest and largest arena |
| the loader's room (1,536 a slot, REGULUS-SPEC 7) | 1,536 | 3,072 | |
| graphics present (way G only) | 0 | 900 | ESTIMATED (2.1) |
| **total** | **~98.8KB** | **~121.7KB** | **about 99-121KB** |

## 3. The disk figure, and how it was derived

LZ4, as Regulus ships its parts:

| piece | low | high | basis |
|---|---:|---:|---|
| the kept program | 13,255 | 13,255 | MEASURED (packed as one stream) |
| mission glue | 1,500 | 4,000 | ESTIMATED, code at 0.75-0.8 |
| the renderer part's image | 19,672 | 19,672 | MEASURED |
| the poses | 2,765 | 6,765 | MEASURED; high = one new enemy kind |
| levels | 7,444 (4 levels) | 14,887 (8) | MEASURED at the eight arenas' sizes |
| graphics presents (way G) | 0 | 2,500 | ESTIMATED |
| **total** | **~44.6KB** | **~61.1KB** | **45-61 clusters** |

LZB instead (Wire Arena's own choice) is about 5.5KB less (MEASURED: the
program 12.0, the renderer 17.4, the poses 2.2, eight levels 12.0KB), at
~191-207 cycles an output byte against LZ4's ~64 (SPEC.md 20.13.5): +1.8-2.0
s on each ~65KB load. That is acceptable for a mode read once (a), and not
for one read at every mission (b, c).

## 4. Fit in RAM

### 4.1 Regulus today (MEASURED, `make regulus`, `rrbudget.py`)

| row | KB | holds | on foot |
|---|---:|---|---|
| V | 14 | VID / VIDC / VP | idle in text mode (needed to come back) |
| W1 | 25 | FLT | **idle** |
| W2 | 42 | R3D (this machine's build) | **idle** |
| M1 | 33 | SHL (and a delta's base at a door) | idle, but small screens/notes may be wanted |
| S | 10 | SND | **needed** |
| X1, X2 | 1 + 1 | (none in a release) | - |
| M2 | 23 | NAV | **idle** (its state is in STATE) |
| M3 | 21 | SCR | **idle** |
| M4 | 35 | STN, or the cockpit composer at a door | idle (a station's screens after the mission) |
| STATE | 10 | the run | **needed** |
| SCENE | 2 | the packet, instruments | idle |
| COMPOSE | 16 | the dirty lists, the 1bpp/2bpp frame | idle in text mode |
| TABLES | 8 | the portraits (ART), the glyphs | portraits for a briefing |
| MODELS | 37 | the panel TEXT (to 7KB), the PROPS (13KB at 17KB), the cockpit's art buffer (5KB at 32KB) | idle; the cockpit's art should be kept so coming back need not compose |
| topic store | 5 | the topics' text | mission text |
| spine | 17 | | needed |
| **claim + spine** | **300 of 454** | headroom **154KB** | |

**Forecast to the plan's end without the on-foot mode** (the 2026-12-07
study's section 4, less what has been built since): Phase 4b's OUT and GAL in
their own slots ~16, MIS ~10, the pilots' portraits 8-12, ship models 4,
music 5, ordinary growth ~20: **+63-67KB, so about 365KB.**

### 4.2 The halves

The owner's restructure keeps the renderer build and the cockpit art as
parts of their own and puts "everything else" in one part (or two halves).
From today's parts (MEASURED, packed as they ship):

| half | modules and data | packed | raw | its slots |
|---|---|---:|---:|---:|
| **space half** | FLT 17,863, NAV 17,863, SCR 13,453 (a delta), PROPS 8,374, the panel TEXT 3,471 | **61,024** | 82,137 | W1 + W2 + M2 + M3 = **111KB** (+ MODELS' 37) |
| base half | VID 8,203, SND 6,998, SHL 16,124, STN 22,844, ART 3,620, the topics 3,800 | 61,589 | 78,195 | V, M1, S, M4, TABLES, topics |
| separate | R3D for this machine (22,752 the base build; 4,730-6,999 a delta), the cockpit composer (6,743 / 9,415) | | | W2, M4 |

The halves are close to equal on disk. On foot, the space half is exactly
what is idle.

### 4.3 The options

How each wait was predicted:

- a read is **0.4 s an `int 13h` call** (the owner's figure; REGULUS-SPEC 2.3
  measured 0.36-0.6 s with the read-ahead);
- a call moves **4.5KB (a track) to 9KB (a cylinder)** of a contiguous part
  on the 360KB disk;
- LZ4 decode is **64-82 cycles an output byte**, or 13.7-17.6 ms a raw KB at
  4.77 MHz. 63.8 cycles were MEASURED on MartyPC's 5150 for Note Pad's LZ4,
  the near-call filter included (SPEC.md 20.13.5). The +18 for a filtered
  stream is the measured filter scan;
- a door that reads nothing costs **1.5-2.5 s** (REGULUS-SPEC 7.4's "later
  door", MEASURED: the bracket left and entered, EXIT and INIT, the mode set
  and the cockpit repainted).

**The model checks against a measurement.** Today's first door reads about
119KB packed (VID, R3D, FLT, SND, SHL, NAV, SCR, ART, TEXT, PROPS) in 19
reads. The model predicts 9.3-16.3 s; MEASURED was 11.1-12.5 s (REGULUS-SPEC
2.3, 7.4).

**(a) Its own slots, nothing freed.** +99-121KB.
- Fit: 399-421KB today (33-55KB spare). At the plan's end, 464-486KB:
  **over the 454KB ceiling by 10-32KB.**
- Going in: a door reading one level (~2KB, one call). Text mode is set and
  the first whole frame presented (40x25: 36k clk) for **~1 s**. With the
  levels resident too (+7-15KB) there is no door: ~0.2 s.
- Coming back: a door with no read, **1.5-2.5 s**. The cockpit's art is
  still in MODELS.
- The mode itself is read once a session: 36-40KB packed and ~56KB raw is
  **2.4-4.6 s**, on the first mission or added to the first door.
- On kern_mega it is the same (the launch claim is conventional memory,
  REGULUS-SPEC 6.3).

**(b-) The renderer part over W1 + W2, the rest in its own slots.** The
renderer (55-63KB) is the only piece too big for one idle slot. W1 + W2 are
67KB together if the carve lays rows 1 and 2 side by side.
- Extra RAM: the module, its bss, the poses, a level and the loader's room,
  **+44-57KB**. 409-422KB at the plan's end: fits, 32-45KB spare.
- Going in: the renderer part and a level (21.7KB packed, 33KB raw):
  3-5 calls and 0.5 s of decode, **2-3 s**.
- Coming back: FLT and R3D again (40.7KB packed on the machine whose R3D is
  the base build, 52KB raw): 5-10 calls, 0.7-0.9 s of decode and the door,
  **4-7.5 s**. On the three machines whose R3D is a delta, the base is read
  into M1, so SHL is read after it (REGULUS-SPEC 7.5). That adds the delta,
  the base's decode and SHL's 16KB: **up to ~12 s**, unless the restructure
  finds the base another scratch.

**(b) "Half of everything": the space half freed.** The mode is read into
the space half's slots: the renderer into W1 + W2 (67KB), the program, its bss
and a level into M2 + M3 (44KB, for 32-40KB), the poses into MODELS below
the cockpit's art buffer (the panel text and the props there are the space
half's, read again on the way back).
- Extra RAM: **0-5KB** (only if the mode outgrows those rows). 365-370KB at
  the plan's end: fits, 84-89KB spare.
- Going in: the whole mode (39-42KB packed, 60-63KB raw): 5-10 calls and
  0.8-1.1 s of decode, **3.3-5.6 s**.
- Coming back: the space-half part and R3D's build (83.8KB packed, 111KB
  raw): 10-19 calls, 1.5-2.0 s of decode and the door, **7-12 s**. That is
  about a first door's length (11-12.5 s today) every time the player walks
  back to the ship. The composed cockpit survives if MODELS' upper 20KB are
  left alone.

**(c) All of it freed.** Everything but the spine, STATE and SND:
- Frees about 256KB, twice what the mode needs.
- Going in: as (b), **3.3-5.6 s**.
- Coming back: the whole "everything" part (122.6KB packed), R3D, the
  composer and composing the cockpit again (1.3-3.3 s, REGULUS-SPEC 13.2.1):
  **12-23 s**. Today's first door plus a run's entry MEASURE 17-21 s.
- It buys no RAM the mode needs and doubles (b)'s wait. **Not recommended.**

**The verdict.**
- **If the mode comes, (b-) is the balance**: half (a)'s RAM, a 4-7.5 s
  wait back on the base machine, and the plan's forecast still fits.
- **(b) is the safe fallback** if the forecast grows. It is the owner's
  "half of everything", and the price is a first-door-length wait on every
  return.
- **(a) is right only if the plan's remaining RAM growth comes in under
  ~35KB.**
- What decides between them is how often a player walks between ship and
  ground. A mission per system, entered and left once, makes the wait a
  pause at a natural break.

## 5. Fit on the 360KB disk

| | clusters |
|---|---:|
| today (`REGULUS.O88` 194,879 bytes and the two folders; MEASURED) | 194 |
| the plan's remainder, packed (ESTIMATED; the 2026-12-07 study's table less what is built: Phase 4b 12, pilots and portraits 14, MIS and its mission and story topics 20, conversations and their outcomes 3-6, the New Run screens and store tiles 3-6, F2 1-2.5, salvage 1, music 4, Phase 6 4.5, Tier B as a delta 6-8, ordinary growth 15-20) | 85-105 |
| the player's files on the game disk (saves, options, F9's recordings) | 10-20 |
| **left for the on-foot mode** | **35-65** |
| the on-foot mode (section 3) | 45-61 |
| **margin** | **-26 to +20** |

**It fits at the lean end and is a few clusters short in the middle** (the
middle estimate, 304 used and a 53KB mode, leaves 3 short). The levers, with
their sizes:
- LZB for the mode's parts: -5.5KB, at +2 s on each load (section 3).
- Four levels rather than eight: -7.4KB. Or levels generated on the guest
  from a seed (arenagen's rules in a few KB of code) in place of stored ones.
- Tier B kept off the 360KB disk: -6-8KB.
- Graphics way T instead of G: -1-2.5KB.
- Retiring slot X2 changes nothing on the disk.

## 6. The biggest unknowns, and a one-day spike for each

1. **Text or graphics, and graphics' real frame rate.** The design question
   is the owner's: does a mission in text mode belong in this game? The
   measurable half: write the CGA mode-4 cell present (and Hercules
   40x16x14) into a Wire Arena test build (`WABENCH=1`), and run the P bench
   at 40 columns on MartyPC's 5150 CGA, its Hercules and `os8088_xt_vga`.
   The prediction to beat is 6-11 fps.
2. **Text mode inside Regulus's bracket, and the way back.** Build a debug
   Regulus with a verb that sets `FSXM_TEXT40`, presents a frame and goes
   back through VID's `PICK`/`SETUP`. Time both ways on MartyPC's three
   machines, and confirm the cockpit's art survives in MODELS.
3. **One 55-63KB segment over two slots.** Does the carve lay W1 and W2 (or
   M2 and M3) side by side on kern_big? On kern_mega every slot is a
   selector of its own, so two claims cannot be one segment. Model a merged
   "W" row (67KB) in `rrbudget.py` and run it on Bochs. The alternative is a
   W2 grown to the renderer's size (+21KB for good).
4. **The mouse on kern_mega.** `OSAPI_MOUSE_REL` is not in the real-mode
   table (SPEC.md 53.2.3), and Regulus's bracket asks for real mode. Mouse
   look there would answer CF = 1 and steer by the keys alone. Price a
   real-mode arm (kernel bytes) or accept keys on kern_mega.
5. **What lives only in a slot.** Reloading FLT, NAV, SCR and R3D in the
   middle of a run is new: today they are read only at the first door or
   after a display change. In a debug build, evict the space half mid-run,
   read it back and compare STATE, SCENE and the next frames
   (`regulusmods`' PIN check is the model).
6. **The real return-door time with the restructured part.** Once the
   "everything" agent lands, measure the calls and seconds for the space
   half on MartyPC's 360KB disk. This report's 4.5-9KB a call is the widest
   assumption it makes.
7. **What a mission is.** Levels, enemy kinds (a non-human enemy is a new
   pose set), objectives, loot into the hold. Nothing is designed. Build one
   mission-sized level with arenagen and one new figure's keyframes, and
   measure both parts.

## 7. Measured, and predicted

MEASURED (host, this tree): every image, bss, part and packed size in
sections 1 and 3; Regulus's slots, segments, claim and clusters (rrbudget,
os88disk); the halves' sizes; Wire Arena's frame rates and cell costs (from
MULTIPLAYER-FPS-PLAN, measured on MartyPC when it was built); the door
times quoted from REGULUS-SPEC.

ESTIMATED: the mission glue, a new enemy kind, the graphics presents, the
plan's remaining RAM and disk, every wait (the model in 4.3), and the
graphics frame rate.

Not done: no emulator run, no code changed; nothing of the on-foot mode
exists.
