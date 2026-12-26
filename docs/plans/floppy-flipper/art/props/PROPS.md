# Event Horizon: the props

Written by `sim/props.py` from ehart's plate; do not edit. `props.json` is the data, this is a reading of it.

A pose is the plate with the prop in that pose over its box, so a copy erases and draws. Lamps are palette on VGA (two indices each: core, halo) and an off/on pair of poses on CGA and Hercules.

| id | kind | class | box (w x h) | poses | VGA | bytes VGA / CGA / Hercules |
|---|---|---|---|---|---|---|
| sling0 | sling | FAST | 40 x 29 | rest, kick | poses | 2320 / 580 / 920 |
| sling1 | sling | FAST | 40 x 29 | rest, kick | poses | 2320 / 580 / 920 |
| bumper0 | bumper | FAST | 32 x 24 | idle, struck | lamp | 0 / 384 / 608 |
| bumper1 | bumper | FAST | 32 x 24 | idle, struck | lamp | 0 / 384 / 624 |
| bumper2 | bumper | FAST | 32 x 24 | idle, struck | lamp | 0 / 384 / 624 |
| spinner0 | spinner | FAST | 24 x 9 | face, threeq, edge, back, blur | poses | 1080 / 270 / 450 |
| spinner1 | spinner | FAST | 24 x 9 | face, threeq, edge, back, blur | poses | 1080 / 270 / 450 |
| plunger | plunger | FAST | 24 x 24 | rest, pull1, pull2, pull3, pull4, pull5, pull6, pull7, pull8 | poses | 5184 / 1296 / 2052 |
| kick | kickback | FAST | 24 x 14 | armed, fired | poses | 672 / 168 / 276 |
| hole | hole | SLOW | 32 x 24 | shut, open | poses | 1536 / 384 / 608 |
| disk | disk | FAST | 56 x 44 | phase 0, phase 11, phase 5 | none | 0 / 1848 / 2940 |
| scoop0 | scoop | AMBIENT | 32 x 26 | rest, sprung | none | 0 / 416 / 656 |
| scoop1 | scoop | AMBIENT | 32 x 26 | rest, sprung | none | 0 / 416 / 656 |
| moon0 | moon | SLOW | 24 x 15 | away, here, hit | poses | 1080 / 270 / 450 |
| moon1 | moon | SLOW | 24 x 15 | away, here, hit | sprite | 0 / 270 / 432 |
| moon2 | moon | SLOW | 24 x 15 | away, here, hit | sprite | 0 / 270 / 432 |
| moon3 | moon | SLOW | 32 x 15 | away, here, hit | sprite | 0 / 360 / 576 |
| moon4 | moon | SLOW | 24 x 15 | away, here, hit | sprite | 0 / 270 / 432 |
| moon5 | moon | SLOW | 24 x 15 | away, here, hit | sprite | 0 / 270 / 450 |
| moon6 | moon | SLOW | 24 x 15 | away, here, hit | sprite | 0 / 270 / 450 |
| moon7 | moon | SLOW | 24 x 15 | away, here, hit | sprite | 0 / 270 / 450 |
| top_lane_1 | lamp | SLOW | 16 x 16 | off, on | indices 96, 97 | 0 / 128 / 208 |
| top_lane_2 | lamp | SLOW | 24 x 16 | off, on | indices 98, 99 | 0 / 192 / 312 |
| top_lane_3 | lamp | SLOW | 24 x 16 | off, on | indices 100, 101 | 0 / 192 / 312 |
| bumper_1_flash | bumper-lamp | FAST | 48 x 28 | off, on | indices 102, 103 | 0 / 672 / 1056 |
| bumper_2_flash | bumper-lamp | FAST | 40 x 28 | off, on | indices 104, 105 | 0 / 560 / 900 |
| bumper_3_flash | bumper-lamp | FAST | 40 x 28 | off, on | indices 106, 107 | 0 / 560 / 900 |
| horizon_1__h_ | drop | MUST | 16 x 11 | off, on | indices 108, 109 | 0 / 88 / 144 |
| horizon_2__o_ | drop | MUST | 16 x 11 | off, on | indices 110, 111 | 0 / 88 / 144 |
| horizon_3__r_ | drop | MUST | 16 x 11 | off, on | indices 112, 113 | 0 / 88 / 144 |
| horizon_4__i_ | drop | MUST | 16 x 11 | off, on | indices 114, 115 | 0 / 88 / 144 |
| horizon_5__z_ | drop | MUST | 16 x 11 | off, on | indices 116, 117 | 0 / 88 / 144 |
| horizon_6__o_ | drop | MUST | 16 x 11 | off, on | indices 118, 119 | 0 / 88 / 152 |
| horizon_7__n_ | drop | MUST | 16 x 11 | off, on | indices 120, 121 | 0 / 88 / 144 |
| stand_up_1 | standup | FAST | 8 x 14 | off, on | indices 122, 123 | 0 / 56 / 88 |
| stand_up_2 | standup | FAST | 8 x 14 | off, on | indices 124, 125 | 0 / 56 / 92 |
| stand_up_3 | standup | FAST | 16 x 14 | off, on | indices 126, 127 | 0 / 112 / 184 |
| stand_up_4 | standup | FAST | 8 x 14 | off, on | indices 128, 129 | 0 / 56 / 92 |
| left_orbit_arrow | lamp | SLOW | 24 x 15 | off, on | indices 130, 131 | 0 / 180 / 288 |
| right_orbit_arrow | lamp | SLOW | 24 x 15 | off, on | indices 132, 133 | 0 / 180 / 288 |
| ramp_arrow | lamp | SLOW | 16 x 15 | off, on | indices 134, 135 | 0 / 120 / 200 |
| left_spinner_lamp | lamp | SLOW | 16 x 8 | off, on | indices 136, 137 | 0 / 64 / 104 |
| right_spinner_lamp | lamp | SLOW | 16 x 8 | off, on | indices 138, 139 | 0 / 64 / 104 |
| lock_1 | lamp | SLOW | 24 x 12 | off, on | indices 140, 141 | 0 / 144 / 240 |
| lock_2 | lamp | SLOW | 24 x 11 | off, on | indices 142, 143 | 0 / 132 / 228 |
| lock_3 | lamp | SLOW | 16 x 12 | off, on | indices 144, 145 | 0 / 96 / 160 |
| wormhole_a_lamp | wormhole | FAST | 24 x 15 | off, on | indices 146, 147 | 0 / 180 / 288 |
| wormhole_b_lamp | wormhole | FAST | 24 x 14 | off, on | indices 148, 149 | 0 / 168 / 264 |
| mode__time_dilation | lamp | SLOW | 24 x 13 | off, on | indices 150, 151 | 0 / 156 / 252 |
| mode__gravity_shift | lamp | SLOW | 24 x 14 | off, on | indices 152, 153 | 0 / 168 / 276 |
| mode__lights_out | lamp | SLOW | 24 x 14 | off, on | indices 154, 155 | 0 / 168 / 276 |
| mode__hawking_radiation | lamp | SLOW | 24 x 14 | off, on | indices 156, 157 | 0 / 168 / 276 |
| mode__spaghettification | lamp | SLOW | 24 x 13 | off, on | indices 158, 159 | 0 / 156 / 252 |
| bonus_2x | lamp | SLOW | 24 x 14 | off, on | indices 160, 161 | 0 / 168 / 276 |
| bonus_3x | lamp | SLOW | 24 x 14 | off, on | indices 162, 163 | 0 / 168 / 276 |
| bonus_4x | lamp | SLOW | 24 x 14 | off, on | indices 164, 165 | 0 / 168 / 276 |
| bonus_5x | lamp | SLOW | 24 x 14 | off, on | indices 166, 167 | 0 / 168 / 276 |
| bonus_6x | lamp | SLOW | 24 x 14 | off, on | indices 168, 169 | 0 / 168 / 276 |
| left_inlane | lamp | SLOW | 24 x 12 | off, on | indices 170, 171 | 0 / 144 / 228 |
| right_inlane | lamp | SLOW | 24 x 12 | off, on | indices 172, 173 | 0 / 144 / 228 |
| left_outlane | lamp | SLOW | 24 x 12 | off, on | indices 174, 175 | 0 / 144 / 240 |
| right_outlane | lamp | SLOW | 24 x 12 | off, on | indices 176, 177 | 0 / 144 / 240 |
| kickback | lamp | SLOW | 24 x 14 | off, on | indices 178, 179 | 0 / 168 / 276 |
| shoot_again | lamp | SLOW | 24 x 12 | off, on | indices 180, 181 | 0 / 144 / 228 |
| jackpot | lamp | SLOW | 32 x 11 | off, on | indices 182, 183 | 0 / 176 / 304 |

**Totals**: 65 props, 44 of them lamps; 88 palette indices (the lamps' own, already in PALETTE.md - no new index); 30 pixel poses on VGA in 15272 bytes; 118 poses on CGA in 16878 bytes; on Hercules 27236 bytes.

## Not a pixel prop, and why

- **The arch gate** and the whole of each orbit foot's wire: 86 units of wire is a 40 x 70 box. Only each foot's free end is a prop (`scoop0/1`, AMBIENT, the first to drop).
- **The hole opening, a lit lock, a wormhole's capture, the kickback firing, the HORIZON targets, the stand-ups, every arrow**: these are lamps. Palette on VGA, an off/on pair here.
- **The slingshots' and bumpers' glow** between hits: the bumper-gradient cycle (palette) on VGA; nothing on the other cards.
- **The moon** is one sprite on VGA (`moon0-vga.png`, pose `here`), drawn at the eight `centre`s; the other cards get a pose pair a position.

- **Bumpers on VGA** are their flash lamps (`vga: lamp`); the pose pair is for CGA and Hercules. **Scoop ends** are not drawn on VGA (`vga: none`).

VGA if a prop's first pose is taken from the plate instead of stored: 10480 bytes.

## Clearance

**No lamp's box holds a pixel a flipper can cover, on any card** (asserted, all 44 lamps). On CGA and Hercules a lamp is its box rewritten from a strip that knows no flipper, and a flipper's pose is its own box rewritten from a picture that knows no lit lamp; so the two may not share a pixel. "Can cover" is the flipper's sprite (`ehart.sprites`) at every one of the model's steps of its swing (163, 163, 206 steps), with 1 pixel round it. The table file's `rb` and `rt` are NOT the painted flipper: they have the ball's radius (8 units) added.

What each flipper paints, over the poses it is shown in (the engine's 6 and the page's 9, rest to up) - the pixels that differ from the plate, as (x0, y0, x1, y1) in the card's own pixels and lines, x1 and y1 one past:

| flipper | VGA | CGA | Hercules |
|---|---|---|---|
| 0 (lower left) | (92, 528, 148, 570) | (92, 529, 147, 569) | (184, 824, 295, 889) |
| 1 (lower right) | (152, 528, 208, 570) | (154, 529, 207, 569) | (304, 824, 417, 889) |
| 2 (upper) | (226, 354, 270, 390) | (226, 354, 269, 389) | (452, 552, 541, 609) |

Every one of those pixels is inside what the flipper can cover (asserted).

A lamp's box is its pixels and one more all round, out to eights. Where that one pixel would put the box under a flipper the box is the lamp's own pixels, out to eights: `ramp_arrow` (208, 346, 16 x 15; its lit pixels are x 210 to 223).

Props that are not lamps and whose box does hold such a pixel: none.

**A lamp's pixels in ANOTHER record's box** (that record's strip then shows the lamp in the strip's own state - a lamp's `on` is the card with every lamp lit, a pose is the card with every lamp off - so whoever writes that box last decides those pixels): bonus_4x in `bonus_3x`'s; bonus_3x in `bonus_4x`'s; bonus_6x in `bonus_5x`'s; bonus_5x in `bonus_6x`'s; bumper_3_flash in `bumper_1_flash`'s; mode__time_dilation in `lock_1`'s; left_orbit_arrow in `scoop0`'s; right_inlane in `sling1`'s; left_spinner_lamp in `spinner0`'s; right_spinner_lamp in `spinner1`'s. The list is held to exactly this (`LAMP_SHARED`, asserted), and it is what there was; the ramp's arrow is in no other record's box and no other lamp is in its box.

Pose 0 of every record equals the card's plate over its box, on all three cards (asserted); the plates show every lamp off - so on CGA and Hercules the plate has the seven HORIZON targets FALLEN (`off`: an empty slot), and `on` is the target standing with its letter (the rule: on while its bit of `drops` is set, which is while it stands).

Every two poses of a prop differ in at least 16 of the card's pixels, on every card (asserted). The least: vga 28 (spinner0, threeq/back); cga 28 (spinner0, threeq/back); herc 19 (spinner1, face/edge). One picture all the same, and listed as such: herc spinner threeq/back.

The CGA pose 0 of every pixel prop equals `eh-cga-plate.png`: True; Hercules against `eh-herc-plate.png`: True.

