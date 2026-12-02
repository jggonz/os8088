# Christmas Tree Decorator: delivery plan

The story list for `apps/xmastree/` (`XMASTREE.O88`). The contract is
[XMASTREE-SPEC](../XMASTREE-SPEC.md); the diary is
[How Christmas Tree Decorator was built](../HOW-XMASTREE-WAS-BUILT.md); what
was actually seen is in [the evidence file](../xmastree/EVIDENCE.md).

Status letters: **P** planned, **B** built (compiles, host-checked), **I**
integrated on the feature branch, **S** seen on the glass in the QA pass,
**R** covered by a suite row that ran in the final pass. A story is not done
at B or I.

## Owner decisions on record

| date | decision |
|---|---|
| 2026-12-01 | The brief: `CHRISTMAS_DECORATOR_CLAUDE_BUILD_PROMPT.md` plus seven concept boards (kept in `docs/xmastree/design/`). No publishing, no pull request, no deployment as part of it. |
| 2026-12-01 | "For machines without a sound card, add PC speaker music." The speaker is a first-class route with its own arrangement of every track; music is on by default there. |
| 2026-12-01 | "If there is a sound card, I prefer MIDI as the music tracks." Tracks are authored as real MIDI arrangements. |
| 2026-12-01 | "Does Adlib music work for Adlib AND sound blaster compatible cards? Maybe that's what we want." Auto plays FM (AdLib-compatible) on any sound card; hardware MIDI is a manual choice. |
| 2026-12-01 | "Can you build a full screen color CGA option?" A sibling program, `XMASCGA.O88`: 320 x 200 in four colours, the same scenes and saves, reached from Decorate > Colour CGA Screen (XMASTREE-SPEC 14). |

## Stories

| id | story | owners | status | evidence |
|---|---|---|---|---|
| US-01 | Start a new scene or continue a saved one | UI, scene | P | |
| US-02 | Choose my space: sixteen rooms, two pages of eight | UI, art, runtime | P | |
| US-03 | Choose a tree with personality: sixteen silhouettes | art, scene, UI | P | |
| US-04 | Decorate the tree: ornaments, garlands, lights, topper | UI, scene, art, runtime | P | |
| US-05 | Decorate the whole room: gifts, cat, wreath, stockings, rugs... | scene, UI, art, runtime | P | |
| US-06 | Fire, snowfall and atmosphere | runtime, scene, art, UI | P | |
| US-07 | Edit without losing work: undo, redo, move, remove, clear | scene, UI | P | |
| US-08 | Holiday music that stays responsive on slow hardware | music, runtime, UI | P | |
| US-09 | Helpful sound effects | music, UI | P | |
| US-10 | Save several named scenes and reopen them after reboot | scene, dist, QA | P | |
| US-11 | Celebrate the finished room | UI, runtime, music | P | |
| US-12 | Use it on my display and sound hardware (VGA, EGA, CGA, Hercules, VESA; XT to 386) | runtime, UI, art, QA | P | |
| US-13 | Install from a compact package and sensible floppies | dist, art, music, lead | P | |

The acceptance criteria of each story are the brief's section 6, unchanged.

## Catalog checklist

Every row must end with real art in the shipped distribution: no selector
entry may borrow another entry's asset.

### Rooms

| id | page | label | character | colour | mono | meta | S |
|---|---:|---|---|---|---|---|---|
| R01 | 1 | Kyiv - Balcony Apartment | compact room, honey parquet, subtle wallpaper, radiator, glazed balcony over apartment buildings | | | | |
| R02 | 1 | Lviv - Old Town Flat | tall arched windows, herringbone parquet, ornate fixed tiled stove | | | | |
| R03 | 1 | Paris - Attic Apartment | sloped mansard ceiling, beams, dormer window, zinc roofs | | | | |
| R04 | 1 | London - Bay Window Flat | three-part sash bay, sage walls, dark boards, unlit cast-iron fireplace | | | | |
| R05 | 1 | Berlin - Altbau Apartment | high ceiling, plaster trim, tall double doors, radiator, pale boards | | | | |
| R06 | 1 | Prague - Rooftop Loft | heavy roof beams, ochre plaster, round gable window, sloped skylight | | | | |
| R07 | 1 | Amsterdam - Canal House | tall narrow room, high sash windows, dark trim, canal-house views | | | | |
| R08 | 1 | Stockholm - Nordic Studio | pale boards, blue-gray walls, deep bright window alcove | | | | |
| R09 | 2 | New York - Brick Loft | exposed brick, factory-grid windows, timber floor, industrial ceiling | | | | |
| R10 | 2 | Miami - Oceanfront Condo | ivory curves, light terrazzo, glass balcony doors, ocean and palms | | | | |
| R11 | 2 | San Francisco - Victorian Flat | ornate wood trim, projecting bay window, warm boards, hillside houses | | | | |
| R12 | 2 | Seattle - Rainy City Studio | fir beams, large picture window, cool tones, rain on glass, evergreens and city | | | | |
| R13 | 2 | Barcelona - Eixample Apartment | geometric tile floor, peach plaster, tall balcony doors, green shutters | | | | |
| R14 | 2 | Tokyo - Compact Studio | small footprint, pale timber, sliding partition, tatami alcove | | | | |
| R15 | 2 | Rome - Courtyard Flat | aged warm plaster, terracotta floor, deep timber casement, courtyard | | | | |
| R16 | 2 | Istanbul - Bosphorus Apartment | teal plaster, arched wooden windows, geometric wood floor, water views | | | | |

### Trees

| id | page | name | appearance | colour | mono | meta | S |
|---|---:|---|---|---|---|---|---|
| T01 | 1 | Classic Fir | full, lush green traditional cone | | | | |
| T02 | 1 | Noble Fir | open blue-green horizontal tiers, visible trunk, generous gaps | | | | |
| T03 | 1 | Blue Spruce | dense cool blue needles, sharp triangle | | | | |
| T04 | 1 | Scotch Pine | irregular rounded tufts of longer green needles | | | | |
| T05 | 1 | Slim Fir | tall, slender, narrow | | | | |
| T06 | 1 | Snowy Fir | white flocked branches over green needles | | | | |
| T07 | 1 | Silver Tinsel | metallic retro silver artificial tree, sparse reflective branches | | | | |
| T08 | 1 | Little Pine | small sparse slightly crooked sapling on a humble stand | | | | |
| T09 | 2 | Scrawny Spruce | very thin trunk, widely separated whorls, lots of bare space | | | | |
| T10 | 2 | Crooked Pine | S-curved trunk, uneven needle clumps, leaning top | | | | |
| T11 | 2 | One-Sided Fir | most branches to one side | | | | |
| T12 | 2 | Long-Legged Fir | long bare lower trunk, small scruffy crown high above | | | | |
| T13 | 2 | Potted Spruce | small living spruce in a terracotta pot | | | | |
| T14 | 2 | Twin-Top Fir | forked trunk, two pointed leaders | | | | |
| T15 | 2 | Droopy Pine | downturned branches, sagging tip | | | | |
| T16 | 2 | Tabletop Tree | tiny sparse evergreen in a small ceramic pot | | | | |

Decorations: XMASTREE-SPEC 5.3 is the list; music: XMASTREE-SPEC 9 and
`apps/xmastree/music/MANIFEST.json`.

## Gates

| gate | what it proves | status |
|---|---|---|
| A | discovery, contracts, a native skeleton that boots | done |
| B | one vertical slice: Kyiv + Classic Fir with real art, an ornament, a gift, the cat, a wreath, snow behind glass, a heat source (London), undo, save/load, one track on FM and on the speaker; memory and XT responsiveness measured | done, two timing targets missed (evidence file) |
| C | all sixteen rooms and trees, both selectors, every decoration category, effects, music library, settings, slots, celebrate | merged; verdict per story is Gate E's |
| D | mono and low-resolution layouts, fullscreen, low memory, the complete distribution in four geometries | merged; verdict per story is Gate E's |
| E | one independent QA pass in emulation, the fix round, the soak union and `test-full` once | QA pass done (three reviewers, 40 findings); fix round in progress |

## Lanes

Lead/integrator; runtime and rendering; UI and interaction; scene and
persistence; art and asset pipeline; music and sound; distribution; QA and
performance. File ownership is XMASTREE-SPEC 13. Each lane works in its own
worktree and reports to a log; the lead integrates on `feat/xmastree`.

## Discovery summary (brief section 1)

The four scout reports this plan stands on are condensed in
[docs/xmastree/DISCOVERY.md](../xmastree/DISCOVERY.md).

## Disks

`python3 tools/os88xmdisk.py table` prints the files on each disk; the
`xmdisk` row and `make xmastreefit` hold the fit. Clusters at the head that
carries the black-and-white tree keyline (content stamp 0x3D00):

| image | disk | used / data clusters | free |
|---|---|---|---|
| `xmastree.img` | 1.44 MB, everything | 2,117 / 2,847 | 730 |
| `xmastree120.img` | 1.2 MB, everything | 2,117 / 2,371 | 254 |
| `xmastree720.img` | 720 KB program disk | 615 / 713 | 98 |
| `xmastree720b.img` | 720 KB rooms and CGA disk | 448 / 713 | 265 |
| `xmastree360.img` | 360 KB program disk | 332 / 354 | 22 |
| `xmastree360b.img` | 360 KB black and white, rooms 2-8 | 331 / 354 | 23 |
| `xmastree360c.img` | 360 KB colour trees, rooms 9-16 | 312 / 354 | 42 |
| `xmastree360d.img` | 360 KB CGA colour disk | 150 / 354 | 204 |

Only a program disk carries `SYSTEM/APPDATA` and the two programs; a content
disk carries packs and its label file. `XMASTREE.WPK` (under the 1 MB
installer cap) leaves out `XMASCGA.O88` and `XMCGA.XPK`.

## Open items and limitations

Recorded as they are found; nothing here is done until it says S or R above.
