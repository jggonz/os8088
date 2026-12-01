# How desktop wallpaper was built

A diary kept as the work happened (SPEC.md 136, `docs/plans/WALLPAPER-PLAN.md`).
Observations and intentions are kept apart; what was tested is named.

## 2026-11-23 - the brief and the one place a ground is laid

The owner asked for Windows 3.1-style wallpaper with one condition: redraw
only what is uncovered, a tiled 4bpp picture plus a 1bpp version, or it is
the full-screen repaint PERFORMANCE.md Part 5 counts as a regression.

Two read-only scouts mapped the ground before anything was designed.
**Observed:** every ground site already goes through `thm_desk` (SPEC 76.2)
with a rect `wm_dmg_gray` has cut to the uncovered region, so the condition
is met by construction IF the wallpaper is laid there and nowhere else, and
if its phase is a function of the absolute position (the dither's own
property). Four sites assumed the ground was a dither or a colour
(`desk_bpat`, its zone gate, the Theme cards, Desk Clock's corner sampling);
each became an item of a story. A held module costs about 27 resident bytes
for its door (WIN95.DRV's shape); kern_small has no theme and reads no
SYSTEM.CFG, so it has no wallpaper.

Codex CLI 0.170.0 drew the four Control Panel mockups (`docs/wallpaper/`)
and the six tile designs (`kernel/wallart/`) from prompts kept beside them.

## 2026-11-24 - five stories at once, and the first bytes that did not fit

Five agents built the art, the core, the two Control Panel faces and Desk
Clock's corners in parallel, each in its own worktree. **Observed:** the
core's resident cost came in under its 128-byte ceiling, but kern_emu had 16
bytes left in its rung and the wallpaper wanted 41. The owner chose a size
pass in kern_emu's own VMware pointer code over crossing the rung (D6), and
then raised `MOD_MAX_KB` from 17 to 18 when kern_mega's `CTRL.DRV` could not
hold the compact page and the gate (D7). Desk Clock learned whether a
wallpaper is laid from `OSAPI_GFX_DESK`'s carry flag (D4), a contract
clarification rather than a new API cell. Browse... was deferred, because the
Standard File dialog's completion proc had to be resident.

## 2026-11-30 - the first QA pass, three merges with main, and a measurement

The first QA pass drove every story through the real UI in QEMU and compared
the glass with each `.WAL` pixel for pixel. It found six defects, one of them
a blocker: opening the wide Wallpaper page faulted on kern_mega, because a
claim's selector had paragraphs added to it. One was older than the feature:
a comment ending in `\` is a NASM line continuation, and it had swallowed a
`ret` on main since 343cb176d1.

Main moved three times during the work and was merged in each time (#412
and #415, then #410, then #413 and #416). **Observed:** after #410, kern_mega's image rung was 11 bytes
over and `CPWIDE.DRV` 396 bytes over its 30 KB bound. The owner chose a size
pass on kern_mega (D10, -16 bytes) and a 31 KB bound for `KERN_BIG` builds
(D11).

A measurement agent then priced the feature on the emulated XT. **Observed:**

- on VGA the wallpaper ground cost about 17 times the dither: 64 ms against
  3.8 ms for the same gfxbench fill;
- a window drag was 42% slower on VGA and 6-8% on CGA and Hercules;
- on CGA, leaving a full-screen program showed 37,290 transient pixels under a
  wallpaper against 6,363 on the plain ground;
- the 360KB system disk had three clusters free.

Each became a fix. The VGA renderer was rewritten to compile each piece's row
once and replay it, four planes at a time, which brought the ground to
11.6 ms. The CGA transient was the drive icons: their zones were left in the
damage region, laid bare, and redrawn a moment later. The fix that was kept
deletes the skip that caused it (D16), and it fixed the Color theme's
identical flash too (78,731 transient pixels to 5,847 moving Paint on VGA),
for five fewer resident bytes. The 360KB disk keeps two built-ins and the
other four ride the utility disk (D12).

## 2026-11-30 - Browse..., and decoding pictures without PiXEL

The owner asked for wallpapers loaded from storage, then narrowed it: PNG and
JPEG only, decoded by the wallpaper feature itself, without loading PiXEL
(D13, D14). The answer is `WALLIMP.O88`, which hosts PiXEL's decoder SOURCE
as its own lazy parts - the pattern the Browser already uses (SPEC 71.30) -
and never runs PiXEL. It fits the picture to a 64-pixel-wide tile, dithers it
to 4bpp and 1bpp, and hands the tile to the wallpaper module through
`OSAPI_DRV_USE` with a new `DRVC_WALL` code, so no API cell was added.

Browse... needed no resident byte after all. An architect agent found that
the Control Panel already has a resident completion proc for dragging a file
onto it, and the Browse round trip is steered through it by one byte in the
module. **Observed:** `CTRL.DRV` on kern_mega ends 29 bytes under its bound.

Building it surfaced the disk again. The tile is saved as
`SYSTEM\APPDATA\DESKWALL.WAL`, and a replace allocates the new file before
freeing the old one (SPEC 18.4). On the 360KB disk a wallpaper could be
chosen once; after that, no setting at all could be saved. `DESKWALL.WAL` is
now written at one fixed size and rewritten in place over its own clusters,
and the owner moved `README.TXT` to the utility disk (D17), leaving 22
clusters free. **Tested:** `wall360` chooses Bricks, Weave and a Browsed
`.WAL` on a fresh 360KB disk, reboots after each, and finds each remembered
with no "Not saved" toast; on a disk cut back to six free clusters it fails.

**Tested on the emulated XT:** an 80,872-byte 640x480 JPEG imports in 33.2
seconds of guest time, from choosing it to the result toast. The tile is
byte-identical to the host converter's (`tools/os88wimp.py`) for the six
pictures tried, on VGA and on CGA.

## 2026-12-01 - the missing glyph, and two failures that were the harness

**The third QA pass found a picture that was not there.** With the wide
Control Panel open over the icon column, a wallpaper applied and the panel
closed, drive A:'s label came back but its glyph did not: the wallpaper
showed through where the disk should be. D16 had let a half-covered icon
cell into the damage region as two fragments, and `ico_core` draws an icon
whole or not at all, so neither fragment drew it. The fix (D18) keeps such a
cell out of the region and draws it whole afterwards: +18 bytes of `.cold`.

**A number had to be corrected in front of the owner.** D16 had measured
6,428 transient pixels on the full-screen exit, against 47,757 before. That
figure was taken with the glyphs missing: of course nothing flashed. With
them drawn the honest number is 45,241. The owner was asked twice, with the
correction, and kept D16 and D18 together (D19). Removing the flash for real
needs an exact per-fragment clip inside `ico_core`, which is resident code
and a follow-up.

**The final pass failed two rows that pass on main, and neither was the
wallpaper.** Both appeared only with `WALLIMP.O88` on the disk, and both
turned out to be test harness races that the new file's timing exposed:

- `modcache`'s double-click opened the wrong file. Listing a disk whose
  `ASSOC.DAT` is stale makes the system rewrite it, and the UI task is busy
  for 3.5 seconds; an icon-less package is read again on every listing, which
  made it 4.1. The scroll helper took a key the busy guest had not yet
  answered for "end of list", the key landed late, and the view moved under
  the click. Main passed by half a second. The helper now waits for an idle
  guest before deciding, and `WALLIMP.O88` got an icon, which saves a real
  user ~400 ms on the XT on every listing of its folder.
- `megacz` lost its 86Box. The harness opened 86Box's control socket to see
  it was ready, closed it, and dialled again; 86Box sometimes refuses that
  second call while still running (3 launches in 12, on main too). The
  leftover processes piled up: nine were found and closed. The harness now
  keeps its first connection.

**What was measured** is in SPEC 136.10: +55 resident bytes on kern_big, +39
on kern_mega, none on kern_small, and no rung crossed; on VGA the wallpaper
ground costs 3.1x the dither it replaces, on CGA 2.7x and on Hercules 2.9x;
a window drag that uncovers ground is 6-8% slower on the emulated XT.
