# RobotChess screenshots

Captured on MartyPC (cycle-accurate 4.77 MHz IBM PC/XT / 5150) by
`docs/roboches/qa/rcqa.py`. In 2-Player mode it plays `1. e2-e4 d7-d5 2. exd5`,
including the Sentry Bot's capture Battle Stage. It then clicks the `INV`
button twice and presses `F` and `Esc`.

| Adapter | Machine | Boot |
|---|---|---|
| VGA 640×480 | `os8088_xt_vga_144` | `build/os8088.img` + `build/roboches.img` |
| EGA 640×350 | `os8088_xt_vga_144` | `VIDEO=ega` tree (`tools/os88build.py build VIDEO=ega robochesdisk`) |
| Hercules 720×348 | `os8088_5150_herc_gla` | `build/os8088-360.img` + `build/roboches360.img` |
| CGA 640×200 | `os8088_5150_cga_gla` | `build/os8088-360.img` + `build/roboches360.img` |

Every adapter has the same five shots (`<adapter>_*.png`):

- `_panel` — after `2. exd5`: the control panel with Black to move, the
  Overlord's portrait, the move log and the captured counts, and the pressed
  `ANIM` and `SND` toggles.
- `_battle` / `_battle_hit` — Battle Stage frames 9 and 19 of 24 of
  "SENTRY: LASER CUTTER ZAP!", with the attacking Sentry in the portrait.
- `_inverted_panel` — after a click on `INV`: board and panel inverted together.
- `_fullscreen_panel` — `F`: full screen, with the `FULL` button pressed.

`vga_battle_zoom.png` and `herc_battle_zoom.png` are frames 4, 9, 14 and 19 of
the Battle Stage at 2×.
