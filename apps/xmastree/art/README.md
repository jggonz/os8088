# XMASTREE art sources

Everything the Christmas Tree Decorator draws in its room view starts here.
`tools/os88xmart.py` is the pipeline; its docstring is the command reference.

## What is committed, and what `make` reads

| path | what | read by |
|---|---|---|
| `rooms/Rnn.png` | a room, 448 x 336, indexed, the 16 EGA colours in index order (13 never used) | `os88xmart.py build` |
| `rooms/Rnn-m.png` | its DESIGNED monochrome twin, 448 x 336, indexed 0 = black, 1 = white | `build` |
| `trees/Tnn.png` | a bare tree, width a multiple of 8, EGA colours, index 13 (FF55FF) = transparent | `build` |
| `trees/Tnn-m.png` | its mono twin: 0 black, 1 white, 2 transparent (a 1-px white halo is part of it) | `build` |
| `sprites/*.png` | decorations, effect frames, small topper forms and palette icons: EGA colours, key 13, frames stacked vertically; `*-m.png` the 1-bit icon-style twin | `build` |
| `deco.toml` | the decoration catalog (XMASTREE-SPEC 5.3): def ids, surfaces, flags, variants (palette remaps or other sources), frames, small forms, icons, pivots, toolbox tab and cell, names | `build` |
| `rooms.toml`, `trees.toml` | placement metadata (anchors, zones, glass, heat source, topper) | `build` |
| `MANIFEST.json` | provenance, schema `xmart/1`: prompt, generator, raw master SHA-256, crop, overrides, source hashes | `build` |
| `draft.json` | per-asset conversion overrides (the art direction knobs) | `draft` only |
| `prompts/*.txt` | prompt bodies; `prompts/sent/<id>.txt` is the EXACT prompt of the selected master | `gen` only |
| `masters/<id>.png` | the selected generator output, palette-quantised to fit the repo (the original's SHA-256 is `master_sha256`); sprites cut from one generated SHEET share the sheet's master, `masters/<run>.png` | nothing (provenance) |

`make` never opens a master, never needs Pillow, and never calls a
generation service: `build` is stdlib only and reads the indexed sources with
its own PNG reader. A source edited by hand fails `build` until
`os88xmart.py record <id> --note "what was touched"` re-hashes it and writes
the note into the manifest.

## Making or remaking an asset

1. `python3 tools/os88xmart.py gen <run> apps/xmastree/art/prompts/<id>.txt` -
   composes the exact prompt (preamble + body), copies the reference crops
   from the owner's concept boards (`~/Repos/xmastree-intake/gen/refs/`), runs
   `codex exec` in `~/Repos/xmastree-intake/gen/<run>/` (never inside a git
   checkout - it hangs), and keeps the generator's UNTOUCHED image as
   `raw.png` (codex sometimes resamples and remaps its own `out.png`; that
   copy is never used).
2. Point `draft.json`'s `<id>.master` at the run and
   `python3 tools/os88xmart.py draft <id>`.
3. `python3 tools/os88xmart.py preview <id> [--composite ...]` and LOOK
   (`~/Repos/xmastree-logs/art-preview/`).
4. `python3 tools/os88xmart.py build` - validation and the size report.

## How a colour source is made (`draft`)

- Rooms: crop the master to 4:3 (default: centred, full height), box-filter
  to 448 x 336 in linear light. Trees and sprites: the FF55FF key (and its
  magenta fringe) is found at master resolution, the content is scaled to the
  target height, the canvas is the content width + 2 rounded UP to 8, bottom
  centre is the pivot, and a target pixel is opaque when >= 50% of its area
  is (a hard 1-bit edge; colour is averaged over opaque area only, so no
  key-tinted fringe).
- Edge-preserving (bilateral) smoothing of the downscaled Lab image, so a
  flat wall picks ONE answer.
- Each pixel becomes one EGA colour or a planned 2x2 checker of two
  (darker half on the even phase, globally phased so neighbouring areas of
  the same mix line up). Candidate pairs are those whose checker is not
  visibly noisy (`pair_contrast`, luminance-dominated) plus a hand list.
  The distance is lightness + hue first; a MORE saturated candidate is cheap
  (the generator paints muted, the EGA 16 are saturated), a less saturated
  one is dear (a teal wall must not go grey).
- A source block that is already mostly one EGA colour keeps it (crisp
  pixel art survives), black is favoured (thin outlines survive), lone
  pixels close to their neighbours are despeckled and a contrast-guarded
  3x3 mode filter removes texture noise without eating seams or mullions.

## How a mono twin is designed

Not a threshold: each colour region gets a luminance LEVEL drawn as a 2x2
pattern (white, 75%, 50% checker, 25%, black) from a tonal plan per class
(`MONO_PLAN`: room, tree, sprite; `mono_plan`/`mono_cuts` per asset);
where two clearly different colours would land on the same pattern the
darker side gets a black edge; a sprite's silhouette ring is black and it
gets a 1-px WHITE halo outside (not under its pivot row) so it reads over
any floor. All patterns are 2x2 and the runtime's row map preserves row
parity, so they survive Hercules (217 rows) and CGA (140 rows) unchanged.

## Decorations (`deco.toml`, XMASTREE-SPEC 4.3 and 5.3)

Decorations were generated as SHEETS (nine ornaments, three toppers, four
gifts, ...) on the FF55FF key; each sprite is a `draft.json` entry with the
sheet as master and a `crop` box around one object. Colour variants are
deterministic palette remaps of one source (`"4:2 12:10"`: red becomes
green), so the mono bank shares one record between them; a picture's
variants are four different sources (`"@pic2"`). Small effects that a
generator adds nothing to (tinsel and bead stamps, light bulbs dim/lit, the
snow dot) are pixel art in `os88xmart.py PROC`, written by
`os88xmart.py proc`. Candle flames get a second frame by `flicker` (every
flame pixel also drawn one row higher); the cat's three idle frames are
three generated frames on one canvas.

`build` writes `XTDECC.BIN` (defs, icons, sprites below `XT_SPR_BANK2`:
tree and lights tabs, effects, icons), `XTDECR.BIN` (the room tab) and
`XTDECM.BIN` (all of them, mono), each <= 65,024 bytes, and checks the three
together with `os88xmpack.py`'s independent reader. `xt_ids.h` gains
`XT_DEC_*` (def ids) and `XT_SPR_*` (sprite indices); `xt_decnames.h` is the
names table (a def's name text id is its def id).

Mono decorations are 1-bit ICONS (the `sprite` tonal plan): black for the
darkest colours, a 50% checker for mid-dark ones, white otherwise, black line
work where two colours meet, the silhouette ring always black.

The BANK adds the HALO (QA qa2-05, DECISIONS 2026-12-01) to every mono
sprite of the tree and lights tabs and of the room tab except the flat
FLOORBACK coverings (rug, tree skirt): the mask grows one pixel all round
(8-neighbour) as WHITE ink, the old edge is the 1-px black outline, and the
body is mostly white - its 50% checker cleared, its solid black features
kept - so white ring / black line / white body reads on white, on black and
on any dither (the tree's foliage, a patterned floor, a brick wall). A bulb
is solid white lit and a black dot dim, ringed either way. The colour and CGA
forms are only re-framed with key so every depth keeps one size and pivot:
the def grows 2 rows (0 or 8 columns: a shift inside the width when it has
the room) and its pivot by the same offset; sprite indices never move. A def
that fits the 40-row palette cell only without those 2 rows and has no icon
keeps its height and loses the top and bottom ring rows (the Nutcracker); the
Angel instead uses its own small form as its palette icon (`icon = "@small"`).

A TREE-TAB ornament's mono form goes further (QA qa2-05 round B): on CGA's
140 rows a white-bodied ornament merged with a snowy canopy, so it is a
SOLID BLACK silhouette (black shows on snow) with a WHITE halo 2 columns x
3 rows deep (white shows on shadow, and the row map keeps 3 rows), the body
scaled down inside the def's existing frame (w, h, pivot unchanged), plus
one small white highlight where the body has room. Toppers, bulbs, path
stamps and room items keep the halo form above.

The PACK gives every MONO TREE the same treatment (QA qa2-09): a black
outline round the colour silhouette and a white keyline outside it, each an
ellipse `TREE_RING` = 2 columns x 3 logical rows thick, so it survives the
row map (R = 140 keeps about 2 rows in 5, a step of 1 or 3 rows, and columns
are never resampled). The mono art inside the silhouette is kept and the
1-px halo of `Tnn-m.png` is replaced; the rings are clipped to the tree's
own w x h, so pivot, stand line, anchors and metadata do not move. The
committed `Tnn-m.png` is unchanged - the keyline is a build step.

The FOUR-COLOUR bank (`XTDEC4.BIN`, QA qa2-12) gives every def sprite a 1-px
black keyline (key pixels 8-touching the body; a body pixel on the sprite's
own edge where there is no room outside), so a red gift reads on a red
carpet. Effects (flames, snow dots) and the path stamps (tinsel, beads,
bulbs: a pixel or two on the tree's green) are left as drawn.

## The row map

A display shows the 336-row room in `rows` rows (VGA 336, EGA 245, Hercules
217, CGA 140): destination row d shows source row s(d), nearest to
XMASTREE-SPEC 3.3's formula `t = ((2d + 1) * 168) / rows`, then `t` or
`t + 1` so that s == d (mod 2). `os88xmart.py selftest` checks it is strictly
increasing for the four row counts in use (it is not for every count: 253).
