# Event Horizon - the palette this concept art uses

Written by `ehart.py`; do not edit by hand. Layout: **glass**. CGA palette: **the mode-5 palette, high intensity (black, light cyan, light red, white)**.

## Ranges

| indices | use | used here |
|---|---|---|
| 0-63 | table art | 61 colours defined; **58 used** by the plate, 60 with the flipper and moon sprites drawn in |
| 64-79 | the ball | none (reserved) |
| 80-95 | display shades, off to full | 16 |
| 96-183 | lamps, two each: core, halo | 44 lamps, 88 colours |
| 184-199 | cycle: accretion disk | 16 |
| 200-207 | cycle: bumper gradient | 8 |
| 208-215 | cycle: wormhole pulse | 8 |
| 216-223 | cycle: orbit chase | 8 |
| 224-231 | cycle: ramp flow | 8 |
| 232-239 | cycle: starfield twinkle | 8 |
| 240-255 | spare | 16 |

**144 of the 160 lamp-and-cycle colours are allocated** (88 lamp + 56 cycle).

### What turns in the lower table (the BASE framing)

Nothing there has a colour of its own: each takes the indices of a cycle that is already turning, so it costs no palette write at run time.

| what | cycle it rides |
|---|---|
| running lights inside both inlane guides | orbit chase |
| running lights along the apron's two edges, toward the drain | orbit chase |
| lights up the plunger lane | orbit chase |
| the two slingshots' starbursts (core and rays) | bumper gradient |
| 34 status lights on the deck plates round the flippers | starfield twinkle |

## Table colours (0-60)

| indices | material | colours | CGA run | pattern |
|---|---|---|---|---|
| 0-0 | black | 000000 | K, levels 0.00-0.00 | 4x4 ordered |
| 1-6 | space | 04040C 080818 0C0C28 141039 201851 312469 | K-C, levels 0.00-0.34 | 4x4 ordered |
| 7-11 | teal | 041420 042435 083949 145561 2D7982 | K-C, levels 0.06-1.00 | 4x4 ordered |
| 12-16 | magenta | 180824 2D0C39 491451 692069 923D8A | K-R, levels 0.06-0.80 | 4x4 ordered |
| 17-24 | hull | 080C14 0C1420 141C2D 1C2439 243149 313D59 3D4D69 4D6182 | K-C, levels 0.00-0.75 | dot grid |
| 25-31 | wall | 20283D 41516D 657596 8A9AB6 AABAD7 D2DFF3 FFFFFF | K-C-W, levels 0.42-1.00 | 4x4 ordered |
| 32-38 | warm | 240404 4D1004 822404 BA4508 E77510 FFB235 FFEB96 | K-R-W, levels 0.00-1.00 | 4x4 ordered |
| 39-42 | red | 3D0810 75101C B61C28 F3453D | K-R, levels 0.25-1.00 | 4x4 ordered |
| 43-46 | cyan | 003951 00698A 24AAC6 8AE7FF | K-C-W, levels 0.15-0.90 | 4x4 ordered |
| 47-50 | violet | 241455 45288E 6D49C6 A686FF | K-R-W, levels 0.15-1.00 | 4x4 ordered |
| 51-54 | brass | 39280C 6D5118 AA862D E7C661 | K-R-W, levels 0.15-0.90 | lines |
| 55-58 | grey | 242428 555559 8A8A8E BEBEC2 | K-C-W, levels 0.00-1.00 | 4x4 ordered |
| 59-60 | green | 084528 289651 | K-C-W, levels 0.25-0.75 | 4x4 ordered |

## Lamps

`core` is the insert, `halo` the ring round it; a HORIZON target is a palette pose (`core` the card's face, `halo` its letter).

| core | halo | lamp | group | pixels | in this picture |
|---|---|---|---|---|---|
| 96 | 97 | top lane 1 | top lanes | 156 | off |
| 98 | 99 | top lane 2 | top lanes | 156 | lit |
| 100 | 101 | top lane 3 | top lanes | 156 | off |
| 102 | 103 | bumper 1 flash | bumper flashes | 220 | lit |
| 104 | 105 | bumper 2 flash | bumper flashes | 220 | off |
| 106 | 107 | bumper 3 flash | bumper flashes | 220 | lit |
| 108 | 109 | HORIZON 1 (H) | HORIZON drop targets | 72 | up |
| 110 | 111 | HORIZON 2 (O) | HORIZON drop targets | 72 | up |
| 112 | 113 | HORIZON 3 (R) | HORIZON drop targets | 72 | up |
| 114 | 115 | HORIZON 4 (I) | HORIZON drop targets | 72 | up |
| 116 | 117 | HORIZON 5 (Z) | HORIZON drop targets | 72 | up |
| 118 | 119 | HORIZON 6 (O) | HORIZON drop targets | 72 | up |
| 120 | 121 | HORIZON 7 (N) | HORIZON drop targets | 72 | up |
| 122 | 123 | stand-up 1 | stand-up lamps | 44 | lit |
| 124 | 125 | stand-up 2 | stand-up lamps | 50 | off |
| 126 | 127 | stand-up 3 | stand-up lamps | 50 | off |
| 128 | 129 | stand-up 4 | stand-up lamps | 50 | lit |
| 130 | 131 | left orbit arrow | orbit, ramp and spinner arrows | 105 | lit |
| 132 | 133 | right orbit arrow | orbit, ramp and spinner arrows | 105 | off |
| 134 | 135 | ramp arrow | orbit, ramp and spinner arrows | 115 | lit |
| 136 | 137 | left spinner lamp | orbit, ramp and spinner arrows | 44 | off |
| 138 | 139 | right spinner lamp | orbit, ramp and spinner arrows | 44 | lit |
| 140 | 141 | lock 1 | lock lamps | 60 | lit |
| 142 | 143 | lock 2 | lock lamps | 60 | off |
| 144 | 145 | lock 3 | lock lamps | 60 | off |
| 146 | 147 | wormhole A lamp | wormhole lamps | 92 | lit |
| 148 | 149 | wormhole B lamp | wormhole lamps | 90 | off |
| 150 | 151 | mode: time dilation | mode lamps | 132 | lit |
| 152 | 153 | mode: gravity shift | mode lamps | 137 | off |
| 154 | 155 | mode: lights out | mode lamps | 140 | off |
| 156 | 157 | mode: hawking radiation | mode lamps | 137 | lit |
| 158 | 159 | mode: spaghettification | mode lamps | 132 | off |
| 160 | 161 | bonus 2X | bonus ladder | 187 | lit |
| 162 | 163 | bonus 3X | bonus ladder | 188 | lit |
| 164 | 165 | bonus 4X | bonus ladder | 186 | off |
| 166 | 167 | bonus 5X | bonus ladder | 186 | off |
| 168 | 169 | bonus 6X | bonus ladder | 187 | off |
| 170 | 171 | left inlane | inlane, outlane, kickback, shoot-again, jackpot | 100 | lit |
| 172 | 173 | right inlane | inlane, outlane, kickback, shoot-again, jackpot | 100 | off |
| 174 | 175 | left outlane | inlane, outlane, kickback, shoot-again, jackpot | 92 | off |
| 176 | 177 | right outlane | inlane, outlane, kickback, shoot-again, jackpot | 92 | lit |
| 178 | 179 | kickback | inlane, outlane, kickback, shoot-again, jackpot | 156 | lit |
| 180 | 181 | shoot again | inlane, outlane, kickback, shoot-again, jackpot | 112 | lit |
| 182 | 183 | jackpot | inlane, outlane, kickback, shoot-again, jackpot | 186 | lit |

## Cycles

| run | cycle | turn | how its pixels are indexed |
|---|---|---|---|
| 184-199 | accretion disk | down | phase along a three-armed log spiral, plus a little noise; thinned by an ordered dither toward the rim, with static hot pixels toward the hole |
| 200-207 | bumper gradient | up | a one-armed spiral inside each bumper's skirt, the three offset by a third of a turn |
| 208-215 | wormhole pulse | down | a two-armed spiral round each scoop, dithered out at its edge |
| 216-223 | orbit chase | up | chevron number up each orbit lane, continued by lights along the arch |
| 224-231 | ramp flow | up | bar number along the ramp's bed, continued by beads down the wire rail |
| 232-239 | starfield twinkle | up | star number mod 8; stepped at half the rate of the others |

`turn` is the way the game rotates the run: `up` moves each colour to the next higher index, which carries a chase up its lane; `down` makes the disk and the wormholes wind inward.

## Size on disk

zlib level 9 over the raw picture as the card holds it, for the PLATE (no sprites, displays blank).

| picture | raw bytes | zlib-9 |
|---|---|---|
| VGA 320x600, one byte a pixel, as shipped here (narrow dither) | 192000 | **44254** |
| VGA, no dither at all (flat bands) | 192000 | 37859 |
| VGA, wide ordered dither | 192000 | 47375 |
| VGA preview (with sprites and display content) | 192000 | 46084 |
| CGA 320x600, two bits a pixel | 48000 | **16966** |
| Hercules 640x936, one bit a pixel | 74880 | **24931** |

## The display's dot grid

`display_dots`, `dot_lines` and `dot_gap` in ehlayout.py; `--dots 64x24` renders the table with another. A glass display's x0 and width are multiples of 8 (ehlayout.check). Here: G1 scanner at x 80-208, y 158-206, G2 helm at x 88-216, y 448-496.

| option | lines of table a display takes | plate zlib-9 |
|---|---|---|
| A: 64x32 dots, 2 lit + 0 dark lines a row | 64 | 43844 |
| B: 64x24 dots, 2 lit + 0 dark lines a row (the default) | 48 | 44254 |
| C: 64x16 dots, 2 lit + 0 dark lines a row | 32 | 44531 |
| D: 64x32 dots, 1 lit + 0 dark lines a row | 32 | 44531 |
| E: 64x32 dots, 1 lit + 1 dark lines a row | 64 | 43839 |

## Files

| file | bytes |
|---|---|
| eh-vga.png | 47031 |
| eh-vga-plate.png | 45210 |
| eh-vga-true.png | 75665 |
| eh-views.png | 91614 |
| eh-cga.png | 21993 |
| eh-cga-plate.png | 20195 |
| eh-cga-views.png | 34395 |
| eh-herc.png | 30572 |
| eh-herc-plate.png | 29579 |
| eh-cover-vga.png | 1130 |
| eh-cover-cga.png | 1130 |
| eh-cover-herc.png | 2127 |
| eh-cover.json | 4468 |
| eh-herc-views.png | 55427 |
| eh-cycle.gif | 1108370 |
| eh-cycle-base.gif | 676812 |
| eh-display-options.png | 21626 |
| eh-views-64x24.png | 91614 |
