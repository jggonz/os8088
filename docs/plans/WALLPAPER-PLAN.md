# Desktop wallpaper - the plan (SPEC.md 136)

The owner's brief, 2026-11-23:

> add Desktop wallpaper (Windows 3.1 wallpaper, OS/2's background bitmap). It
> would only be acceptable if it redraws just the uncovered areas, a tiled
> 4bpp picture plus a 1bpp version. Otherwise it becomes the full-screen
> repaint that PERFORMANCE.md Part 5 counts as a regression. Use codex image
> gen cli to generate the design for the vga/vesa control panel and for the
> regular control panel.

Contract: SPEC.md 136. Diary: `docs/HOW-WALLPAPER-WAS-BUILT.md`. Design
reference: `docs/wallpaper/` (mockups and their prompt), `kernel/wallart/`
(tile sources and their prompt).

Built with `/story-fanout`: one agent per file-disjoint story, merged into
`feature/wallpaper` as each finishes, then ONE QA pass in emulation, a fix
round, and the final pass once.

Status letters: `-` not started, `B` building, `I` integrated into
`feature/wallpaper`, `S` seen working in the QA pass, `X` deferred.

## Stories

| id | agent | status | story | done when |
|---|---|---|---|---|
| W0 | lead | I | The contract (SPEC 136), this plan, the mockups and tile art kept as source | committed on `feature/wallpaper` |
| W1 | `art` | S | As a user, I find six built-in wallpapers on my system disk, each a 4bpp tile and a 1bpp tile, made from art kept as source | `tools/os88wall.py` builds `build/wall/*.WAL` from `kernel/wallart/`; `t_wall` (fast) checks every file against SPEC 136.2; the files are in `SYSTEM\WALLPAPR\` on the system disks (360KB measured, SPEC 136.10) |
| W2 | `core` | S | As a user with a wallpaper chosen, I see it tiled behind every window on VGA, EGA, CGA, Hercules and VESA, on a second display too, and moving a window redraws only what it uncovered | `gfx_wall` + the `thm_desk` arm + `WALL.DRV` (three renderers) + boot and `vid_switch` apply + `'WP'` + `CPG_WALL` + `desk_bpat`; kern_big, kern_emu and kern_mega build; resident <= 128 bytes and no rung crossed on any kernel; one boot per adapter looked at; a gfxbench case exists |
| W3 | `cpw` | S | As a VGA/VESA user, I pick a wallpaper from a gallery of thumbnails on the wide Control Panel's Wallpaper page, or Browse... for a `.WAL` of my own | the page per the mockups, through `CPG_WALL`; looked at on VGA 640x480 and VESA 1024x768 |
| W4 | `cpc` | S | As an EGA, CGA or Hercules user, I pick a wallpaper on the compact Control Panel's Wallpaper page and see a preview at my screen's depth | the page per the mockups, through `CPG_WALL`; looked at on EGA and CGA; `CTRL.DRV` within its bound on every kernel |
| W5 | `pkg` | S | As a Desk Clock user, its transparent corners show the wallpaper, not a dither | `dk_gsample`'s rebuild replaced by `OSAPI_GFX_DESK` under a wallpaper (SPEC 136.5 item 4); looked at |
| W7 | `brk`, `brw` | S | As a user on either Control Panel face, I press Browse... and pick a `.WAL`, a PNG or a JPEG on any drive and folder, and it becomes my wallpaper | Standard File through the resident `cpf_cp_ondrag` with no new resident byte; the gate's HERE/MEM/BROWSE verbs; the `DRVC_WALL` door; `DESKWALL.WAL` rewritten in place; looked at on CGA (compact) and VGA/VESA (wide); `wallbrowse`, `wall360` |
| W8 | `wimp` | S | As a user, a PNG or JPEG I pick becomes a 64-wide tile in colour and in black and white, decoded on my machine without PiXEL | `WALLIMP.O88` hosting `pxpng`/`pxjpeg` as source (SPEC 136.12.6-9); the guest's tile byte-identical to `tools/os88wimp.py`; Esc mid-decode changes nothing; XT timing; `wallimp`, `wallimpxt` |
| W9 | `brt` | S | As a maintainer, the wallpaper on the glass, Browse, import, the 360KB disk and the VGA renderer each have a row that goes red when they break | `deskwall`, `wallbrowse`, `wallimp`, `wall360`, `wallimpxt`, `walljit`, `t_wall`'s disk checks; SPEC 136.11, 136.12.10 |
| W6 | lead | - | QA in emulation over every story and adapter, the fix round, the final pass, the measurements of SPEC 136.10 | QA list below empty or deferred with reasons; soak union + `test-full` green; PR body with screenshots per adapter |

W5 is integrated in its reduced form (below).

## Owner decisions taken

| # | date | decision |
|---|---|---|
| D4 | 2026-11-24 | `OSAPI_GFX_DESK` returns CF = 1 when it laid a wallpaper (a contract clarification, no PKG_FMT bump), so Desk Clock can tell |
| D6 | 2026-11-24 | kern_emu crosses no rung: a size pass in its own VMware pointer code (-46 bytes, SPEC 136.10.1) rather than the +512 rung. Dropped at the merge with main (2026-11-30): main's kernel size pass 21 leaves kern_emu 110 bytes in its rung with the wallpaper, so main's code stands unchanged |
| D7 | 2026-11-30 | `MOD_MAX_KB` 17 -> 18, because kern_mega's `CTRL.DRV` could not hold the compact page and the gate under 17 KB |
| D10 | 2026-11-30 | kern_mega crossed its image rung by 11 B after merging #410: a behaviour-equivalent size pass of at least 11 B in kern_mega's `.text`/`.bss`, no rung crossed |
| D11 | 2026-11-30 | `CPWIDE.DRV` passed `MOD_MAX_KB` 30 (31,116 big / 31,146 mega): raise it to 31 on the KERN_BIG builds; kern_small stays 18 (SPEC 2.8.1, 135.12, 136.10.2) |
| D12 | 2026-11-30 | the 360KB system disk carries only BRICKS and WEAVE in `SYSTEM\WALLPAPR\` (696 of 706 clusters, 10 free, so DESKCAL.DAT fits); CIRCUIT, FLOPPIES, WAVES, STONE ride `util360.img`'s `\WALLPAPR\` (99 of 354). Other geometries keep all six. The compact page greys the absent four (SPEC 136.8.7, 136.10.3) |
| D13 | 2026-11-30 | Browse... in this PR, accepting `.WAL` and pictures |
| D14 | 2026-11-30 | no PiXEL app: PNG and JPEG only, decoded by the wallpaper feature's own package hosting PiXEL's decoder source; tile = fit width 64, height by aspect in steps of 8, centre-crop past 64; package door `OSAPI_DRV_USE` + `DRVC_WALL` 0FEh, no ABI bump; the wide face applies at once; imports are not gallery cards |
| D15 | 2026-11-30 | `WALLIMP.O88` in `SYSTEM\` on the 720KB, 1.2MB, 1.44MB, emu and mega system disks; at 360KB on `util360.img`'s root |
| D16 | 2026-11-30 | the icon-zone flash: delete the Color bail in `desk_zones_r_x` (-5 B resident on kern_big, kern_emu, kern_mega), fixing Color's identical transient too |
| D17 | 2026-11-30 | `README.TXT` leaves the 360KB system disk for `util360.img`'s root, so `DESKWALL.WAL` (6 clusters) and `SYSTEM.CFG` (2) fit: 22 free |
| D18 | 2026-12-01 | QA-14: on a wallpaper or Color ground a desktop cell enters the damage region only when the clip leaves it whole; a cell the region would cut stays owed and is drawn whole after the ground (`desk_zones_r_x`, +18 B `.cold`), because `ico_core` clips whole-or-nothing |
| D19 | 2026-12-01 | keep D16 and D18 together (net +13 B `.cold` against main at the time), after the correction that D16's 6,428 transient pixels were measured with the drive icons' pictures missing; D18's honest figure is 45,241 against 47,757 before either |

## QA list

(The QA pass writes here: what was done, seen, expected, adapter, screenshot.)

The QA pass (2026-11-30, feature/wallpaper 006ff20a1, `~/Repos/wallpaper-logs/qa-report.md`) drove every story through the real UI in QEMU. Seen working (the screen compared pixel for pixel with the `.WAL` at absolute x mod cw, y mod ch): the wide page on VGA (choose, Apply, `'WP'` + `DESKWALL.WAL` written, back after a reboot, None back to the theme's ground), window drags, drive icons, all four themes, Desk Clock's white corners; the compact page on EGA, CGA and Hercules with persistence; VESA 1024x768 off the system disk; kern_mega's compact page; a corrupt `.WAL` refused with a toast; no Wallpaper row on kern_small.

| # | adapter | seen | expected | fix |
|---|---|---|---|---|
| QA-1 | VGA, VESA | Browse... drawn greyed on the wide page | not drawn (D8: deferred) | fixa |
| QA-2 | Hercules, CGA | BRICKS mono tile: a dark vertical band every 64 px (its left 16 columns are darker); STONE milder. The glass matches the file - it is the art | an even, seamless mono tile | fixb |
| QA-3 | VESA | `vesa.img` carries no `.WAL`, so its gallery shows only None | the six built-ins | fixb |
| QA-4 | - | SPEC 136.7.3 says Apply passes the full path (D3 made it the bare name); the toast's stated length; "unavailable" capitalised differently on the two faces | consistent text | fixa |
| QA-5 | kern_big | PRE-EXISTING on main since 343cb176d1: a comment ending in `\` at `desk.inc:1483` is a NASM line continuation and swallows the next line's `ret` | the `ret`, and a gate against the trap (it bit this round's boot apply too) | fixc |
| QA-6 | kern_mega | **blocker**: opening the wide Wallpaper page faults `0D err 11C0 at 10B4:269C`; `cpl_load` adds paragraphs to a claim's SELECTOR | the page works on kern_mega | fixa |

Second round (2026-11-30, after the merge with main and the measurement pass):

| # | adapter | seen | expected | fix |
|---|---|---|---|---|
| QA-7 | VGA | the wallpaper ground costs ~17x the dither (64,080 us vs 3,769 for a gfxbench fill) | within a small multiple of the dither | fixe: the compiled-row renderer, four planes per row (11.6 ms) |
| QA-8 | CGA | the full-screen exit showed 37,290-47,757 transient pixels under a wallpaper (6,363 plain): the icon zones were laid bare and redrawn | no more than the theme ground | D16 + D18: 45,241 (D16's 6,428 was measured with the icons' pictures missing - QA-14); an exact clip in `ico_core` is a follow-up |
| QA-9 | 360KB | 3 free clusters: DESKCAL.DAT and DESKWALL.WAL do not fit | the system disk keeps working | D12, then D17 |
| QA-10 | 360KB | a wallpaper can be chosen once per disk (a replace allocates before it frees), and after it SYSTEM.CFG cannot be written | every choice saved and remembered | `DESKWALL.WAL` fixed-size and rewritten in place (brk) + D17; `wall360` |
| QA-11 | compact page | absent built-ins (on the 360KB disk) still offered | greyed | fixf: `cp_wal_probe` |

Found by the agents while building and fixed before integration: WALLIMP's mono tile loop never ended (the import hung at the end of the decode); WALLIMP's Cancel button was never drawn; a closing package takes its own toast with it, so WALLIMP waits out its result toast (SPEC 136.12.6 step 9).

The third QA pass (2026-11-30, feature/wallpaper 3603ce204, `~/Repos/wallpaper-logs/qa2-report.md`) drove Browse... and import on EGA, VESA 1024x768, Hercules, kern_mega and kern_emu. Seen working: a `.WAL` and a JPG/PNG import applied on every one of them; the Hercules import matches `tools/os88wimp.py`'s mono plane with 0 differing ground pixels; WALLIMP's kern_mega arm loads its parts with no fault; a corrupt `.WAL`, a text file named `.PNG`, an over-limit PNG and a damaged PNG are each refused with SPEC 136.12.9's toast and change nothing; interlaced and 16-bit PNGs and a progressive JPEG on CGA import; every toast fits 24 characters.

| # | adapter | seen | expected | fix |
|---|---|---|---|---|
| QA-12 | EGA, Hercules | the open compact page keeps its old preview (and on Hercules the None radio) after an import applies, until reopened | the page shows the new state at once (SPEC 136.12.6 step 9) | fixg (1bbedfd9a), looked at |
| QA-13 | VGA, VESA, kern_mega | the open wide page keeps None, 'None - no picture', an empty preview and an enabled Apply after Browse applies a `.WAL` or an import | the page names what is shown | fixg (1bbedfd9a, `cp_unpromise`), looked at |
| QA-14 | VGA, kern_mega | the wide panel over the icon column, a `.WAL` applied, the panel closed: drive A:'s glyph is missing (label drawn, wallpaper under it); Browse and Cancel are fine | every icon redrawn whole | fixg: D18 (d2cdd1733), looked at on VGA and kern_mega |

The final pass (2026-12-01): the soak union of every named row (111) plus the Bochs rows in the container. Its failures, and what each was:

| row | seen | cause | fix |
|---|---|---|---|
| `deskbench` and six more | no `README.TXT` on the 360KB disk | D17 moved it; the rows assumed it | `tools/os88fixture.with_readme` copies the shipped CZ bytes and their hint cells (fixr) |
| `modcache` | CALC.O88 on B: refused, LD_EBAD - only with `WALLIMP.O88` on the disk | a race in `os88ui.scroll_to`: an ArrowDown the busy UI task (B:'s `ASSOC.DAT` flush) took late scrolled the view under the double-click, which opened FSCHECK.DRV. Main passes by ~0.5 s | `scroll_to` calls a stall the end of the list only on an idle guest (fixw, f4681cd80); `WALLIMP.O88` given an icon so a listing no longer reads it (+63 B on disk, 0 resident) |
| `megacz` | 86Box "not running" on a later leg; orphaned 86Box processes | `os88box.launch` closed its readiness connection and redialled; 86Box refuses a redial straight after a hang-up (3 of 12 launches, main too) | the Box keeps the probe's connection (fixw, 3d1da6d0c): 12 of 12; and the row now scrolls to the Floppy page, the list's ninth row since the Wallpaper page (f8bb9e703) |
| `machines` | four wallpaper rows named the IBM 5150 romsets | | through `os88marty.machine` (696c3898b) |
| `joystick`, `gfxlk`, `rdicon` | a stale MartyPC staging; host-starved timeouts | not this change | `make marty`; green on a quiet host |
| `megamod` | the Tracker leg's audio 48% audible | PRE-EXISTING: fails identically on main | none here |

## Deferred

- **The wallpaper under Desk Clock's corners** (W5's full form): over a wallpaper the dial's corners are composed WHITE (the probe of D4 tells it). Showing the picture there is ~450 B, makes the face cache unusable under a wallpaper (every paint composes the whole face, ~3x) and flashes bare wallpaper over the damage once a second. pkg-report.md has the analysis.
