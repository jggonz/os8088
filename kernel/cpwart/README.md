# Wide Control Panel artwork (SPEC.md 135.6)

`cp-icons-16.png` (176x48, thirty-three 16x16 cells, 11 x 3) and `cp-icons-32.png`
(416x32, thirteen 32x32 cells) are the SOURCE of every icon in `CPWIDE.DAT`.
They were generated on 2026-11-21 by Codex CLI 0.170.0's built-in image
generation from `ICON-PROMPT.md` (verbatim), with the three mockups in
`docs/cpwide/` attached as style references:

    codex exec --skip-git-repo-check --sandbox workspace-write -C <dir> \
        -i cp-drivers-vga-640x480.png -i cp-display-vesa-1024x768.png \
        -i cp-theme-vga-640x480.png < ICON-PROMPT.md

Every pixel is one of the 16 EGA/VGA palette colours or the key #FF00FF
(transparent). `tools/cpwdat.py` converts them deterministically; nothing in
`make` calls a generation service. To change an icon, edit the PNG by hand
(or regenerate and keep the new prompt here), then rebuild.

**The Wallpaper icons (2026-11-23, SPEC.md 136.7.6)** are cell 32 of the 16x16
sheet and cell 12 of the 32x32 one. They are drawn as pixel art by
`addwall.py` in the sheets' own palette, not generated: the script also re-laid
the 16x16 sheet from 16 x 2 to 11 x 3 so that 33 cells fill it with no blank
one (a blank cell is 160 bytes of the asset block). Cells keep their index
order, so no existing `CWI16_*` moved; in `kernel/cpwfmt.inc` the Wallpaper
cell is `CWI16_WALL` (slot 26, `; cell 32`), because the block stores each
distinct cell once (SPEC.md 135.6).
