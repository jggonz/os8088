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
| W3 | `cpw` | I | As a VGA/VESA user, I pick a wallpaper from a gallery of thumbnails on the wide Control Panel's Wallpaper page, or Browse... for a `.WAL` of my own | the page per the mockups, through `CPG_WALL`; looked at on VGA 640x480 and VESA 1024x768 |
| W4 | `cpc` | S | As an EGA, CGA or Hercules user, I pick a wallpaper on the compact Control Panel's Wallpaper page and see a preview at my screen's depth | the page per the mockups, through `CPG_WALL`; looked at on EGA and CGA; `CTRL.DRV` within its bound on every kernel |
| W5 | `pkg` | S | As a Desk Clock user, its transparent corners show the wallpaper, not a dither | `dk_gsample`'s rebuild replaced by `OSAPI_GFX_DESK` under a wallpaper (SPEC 136.5 item 4); looked at |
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

## Deferred

- **Browse... on the wide page** (and the compact one): the Standard File dialog's completion proc must be a near proc in the kernel segment, which a module cannot be, so it needs a resident thunk; kern_emu had 5 bytes of margin after D6 (110 since the merge with main, but kern_mega's image rung has 8). A later PR, with a resident budget of its own.
- **The wallpaper under Desk Clock's corners** (W5's full form): over a wallpaper the dial's corners are composed WHITE (the probe of D4 tells it). Showing the picture there is ~450 B, makes the face cache unusable under a wallpaper (every paint composes the whole face, ~3x) and flashes bare wallpaper over the damage once a second. pkg-report.md has the analysis.
- **A user's own `.WAL`** follows from Browse...: until then the gallery is what is in `SYSTEM\WALLPAPR\` (the wide face lists that folder, so a file copied there appears).
