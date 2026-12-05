# Wide Control Panel artwork (SPEC.md 135.6)

`cp-icons-16.png` (256x48, 16x16 cells, 16 x 3; cells 0-33 used) and `cp-icons-32.png`
(448x32, fourteen 32x32 cells) are the SOURCE of every icon in `CPWIDE.DAT`.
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

## The joystick icons (2026-11-23)

Cell 32 of `cp-icons-16.png` (row 2, col 0; past the Wallpaper's cell 33 that row is the key)
and cell 12 of `cp-icons-32.png` are the joystick, `CWI16_JOY` / `CWI32_JOY`.
Codex generated them, with the joystick page mockups, from
`docs/joystick/MOCKUP-PROMPT.md` (the prompt, verbatim; the sources are
`docs/joystick/joy-icon-16.png` and `joy-icon-32.png`). They were pasted into
the sheets unchanged: both already used only palette colours and the key.

## The Wallpaper icons (2026-11-23, SPEC.md 136.7.6)

Cell 33 of `cp-icons-16.png` (row 2, col 1, right after the joystick) and cell
13 of `cp-icons-32.png` are the Wallpaper page, `CWI16_WALL` (slot 24 since the CPWIDE size pass,
`; cell 33`) / `CWI32_WALL`. They are drawn as pixel art by `addwall.py` in the
sheets' own palette, not generated. The script first ran before the joystick
landed and re-laid the 16x16 sheet 11 x 3 with the Wallpaper at cell 32; when
main's joystick took cell 32 and cell 12 (the 2026-11-30 merge), the script was
rewritten to draw the same pixels over the joystick sheets' first spare cell
and to widen the 32x32 sheet by one cell, so no existing `CWI16_*` or
`CWI32_*` moved.
