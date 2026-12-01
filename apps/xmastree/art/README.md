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
| `sprites/*.png` | style-test sprites (gift, wreath, cat, fire strip: frames stacked vertically) | `build` |
| `rooms.toml`, `trees.toml` | placement metadata (anchors, zones, glass, heat source, topper) | `build` |
| `MANIFEST.json` | provenance, schema `xmart/1`: prompt, generator, raw master SHA-256, crop, overrides, source hashes | `build` |
| `draft.json` | per-asset conversion overrides (the art direction knobs) | `draft` only |
| `prompts/*.txt` | prompt bodies; `prompts/sent/<id>.txt` is the EXACT prompt of the selected master | `gen` only |
| `masters/<id>.png` | the selected generator output, palette-quantised to fit the repo (the original's SHA-256 is `master_sha256`) | nothing (provenance) |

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
pattern (white, 75%, 50% checker, 25%, black), with `mono_cuts` per asset;
where two clearly different colours would land on the same pattern the
darker side gets a black edge; a sprite's silhouette ring is black and it
gets a 1-px WHITE halo outside (not under its pivot row) so it reads over
any floor. All patterns are 2x2 and the runtime's row map preserves row
parity, so they survive Hercules (217 rows) and CGA (140 rows) unchanged.

## The row map

A display shows the 336-row room in `rows` rows (VGA 336, EGA 245, Hercules
217, CGA 140): destination row d shows source row s(d), nearest to
d * 336 / rows with s == d (mod 2), strictly increasing; |s - d*336/rows| <=
1.5. `os88xmart.py selftest` checks it for every row count 100..336.
