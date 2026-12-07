# Regulus Run: where the disk and the RAM go, and what would give them back

**A measurement and design study, not a description.** Taken 2026-12-07 on
`2afd4318c` (the Regulus branch), in a Linux container, by building
`make regulus regulusdisk` into a private tree and measuring the built parts
on the host. No emulator was run: every door time below is PREDICTED from
instruction and read counts against the door times REGULUS-SPEC 7.4 measured,
and says so. True of that tree; not maintained. It answers the owner's
question of 2026-12-07: *"given how quickly we are eating up disk space (and
maybe ram?), we are almost certainly not going to fit FPS missions ... Could
the different renderers share most of their code once, and only need to load
the differences? ... what is, today, swapped in and out of [the module
cache]?"*

## The short answer

- **Disk.** `REGULUS.O88` is **221,192 bytes, 220 of the 360KB disk's 354
  clusters**. The four R3D builds are **88,027 bytes packed: 40% of the
  file**; the three VID builds another 21,806. The rest of the plan
  (weapons, fuel, ships, shops, pilots, missions, music, Tier B, ordinary
  growth) is forecast at **about 105-120KB packed**, which on today's
  packing fills the 360KB disk to within a few clusters **before** any
  on-foot mode. Only 360KB is under pressure: the 720KB disk is at 220 of
  713 clusters, the 1.2MB and 1.44MB at under a fifth.
- **The owner's idea works, and better than the byte diff suggested.** At
  SOURCE level 74% of an R3D build is the same lines in all four builds
  (89% for the three 1bpp/2bpp builds, 93% for any pair of them). Shipping
  ONE build whole and the other three as **deltas aligned by the
  assembler's own listings** - decoded straight into the slot, then one add
  pass with the base - packs the other three into **4,666, 6,984 and 5,890
  bytes** where they take 21-22KB each today: **R3D 88,027 -> 39,995
  bytes, -48,032**, round trip proved byte for byte on the host. The same
  for VID: **-7,996**. **About 56 clusters back, with no change to any
  renderer source and nothing at draw time**; the price is about +1.0-1.4 s
  on the FIRST door of the three machines that are not the base (predicted),
  and nothing on the base machine - which can be the owner's 5150
  (Hercules beside a CGA, R3D's `rr3dh` build).
- **RAM.** Launch claim 292KB + spine 16 = **308KB of the 454KB ceiling**.
  The **module cache (50KB) never saves RAM as it is sized today**: its rows
  are derived to hold EVERY KEEP module on every machine, so nothing is ever
  evicted in a real session, and NAV, SCR, STN and DBG - each with a slot of
  its own (STN's shared only with the cockpit composer) - are simply in RAM
  twice whenever they are loaded: **up to 50,280 bytes held twice**. Making
  NAV, SCR and DBG resident in their own slots (PIN) returns **38KB**, and
  their images write nothing into themselves by a fixed address (measured).
- **The on-foot mode fits in RAM** (its own 60-80KB slot plus art is 70-100KB
  against 146KB of headroom today, comfortably once the cache is trimmed) and
  **does not fit on the 360KB disk** unless the renderer deltas are done and
  it stays near 40-50KB packed. A two-disk 360KB set, or 720KB as the
  smallest single disk, is the owner's decision (questions at the end).

## 1. The disk map (MEASURED)

Every part as it sits in the file: raw (the image nasm or the generator
wrote) and packed (os88pkg.py's LZ4 with the near-call filter where it is
shorter; the spine's own image LZB, as os88pkg chooses). A 360KB disk is 354
clusters of 1KB.

| part | raw | packed | packed/raw | KB on disk | of 354 clusters |
|---|---:|---:|---:|---:|---:|
| R3D build `rr3dh` (Hercules beside a colour card) | 28,245 | 22,455 | 80% | 21.9 | 6.2% |
| R3D build `rr3dc` (CGA) | 27,765 | 22,265 | 80% | 21.7 | 6.1% |
| R3D build `rr3dk` (a lone Hercules) | 28,201 | 22,111 | 78% | 21.6 | 6.1% |
| R3D build `rr3dp` (VGA, EGA) | 27,230 | 21,196 | 78% | 20.7 | 5.8% |
| NAV `rrnav` | 20,001 | 16,874 | 84% | 16.5 | 4.7% |
| SHL `rrshl` | 17,496 | 13,628 | 78% | 13.3 | 3.8% |
| SCR `rrscr` | 16,131 | 13,567 | 84% | 13.2 | 3.7% |
| FLT `rrflt` | 17,362 | 13,028 | 75% | 12.7 | 3.6% |
| STN `rrstn` | 11,934 | 10,428 | 87% | 10.2 | 2.9% |
| the spine `regulus.bin` (LZB) | 10,288 | 8,143 | 79% | 8.0 | 2.2% |
| cockpit composer, Hercules `rrckh` | 12,743 | 7,992 | 63% | 7.8 | 2.2% |
| VP `rrvp` (VGA, EGA) | 8,181 | 7,383 | 90% | 7.2 | 2.0% |
| VID `rrvid` (Hercules) | 8,252 | 7,329 | 89% | 7.2 | 2.0% |
| VIDC `rrvidc` (CGA) | 7,922 | 7,094 | 90% | 6.9 | 2.0% |
| SND `rrsnd` | 8,230 | 6,984 | 85% | 6.8 | 1.9% |
| cockpit composer, CGA and mode 0Dh `rrckl` | 11,319 | 6,174 | 55% | 6.0 | 1.7% |
| PROPS (14 models) | 8,162 | 5,704 | 70% | 5.6 | 1.6% |
| ART (2 pilots' portraits, the comms) | 6,303 | 3,620 | 57% | 3.5 | 1.0% |
| TEXT (the panel's flight text) | 4,455 | 3,027 | 68% | 3.0 | 0.8% |
| DBG `rrdbg` | 2,214 | 2,056 | 93% | 2.0 | 0.6% |
| headers and paragraph alignment | | 134 | | 0.1 | |
| **`REGULUS.O88`** | **282,434** | **221,192** | **78%** | **216.0** | **61.0%** |

The volume shows **220/354 clusters** (the file, `SYSTEM` and `APPDATA`):
**134 clusters free**. Grouped: R3D x4 **88,027** (39.8%), VID x3 **21,806**,
the composers x2 **14,166**, everything else **97,193**.

**The "24 cockpit art binaries" (`build/rrgen/rrck-*.bin`, 66,957 bytes) are
NOT on the disk.** They are `rrpanel.py`'s host copies of what the composer
WRITES at run entry, kept for `rrckemu`/`regulusckart` to compare against.
What ships is the two composer parts above: one layout per family plus each
ship's ops (`rrckl`: tiles 2,208, layout 1,432, eight ships' ops 5,222, code
2,425; `rrckh`: tiles 384, layout 2,318, ships 7,607, code 2,402). That
already IS the "base plus overwrites per adapter" scheme the owner once
suggested, and it is 3-4x smaller than the alternative: the 24 streams pack
to 55,202 bytes one by one, or 39,149 as one stream per adapter - against
**14,166** for the composers.

**Code packs badly; that is why the renderers dominate.** Module images
pack to 75-93% (LZ4 with the E8 filter); data parts to 55-70%. The repeats
LZ4 finds INSIDE one build are few - the repeats BETWEEN builds are what the
four separate streams cannot see.

## 2. The renderers: what is the same, and four ways to store it once

### 2.1 What is identical at source level (MEASURED from the listings)

The four builds are `rr3d.asm` and its includes assembled with `R3_FMT` =
1BPP, 2BPP, PLANAR16, and 1BPP with `R3_CARD`. Comparing the NASM listings
routine by routine (a routine = the bytes from one non-local label to the
next; 225 of them):

| class | routines | bytes (h / c / p / k) |
|---|---:|---|
| the same BYTES in all four | 54 | 6,175 each |
| the same SOURCE LINES, different bytes (addresses moved) | 84 | 10,817 each |
| present in all four, with `%if`s inside | 32 | 9,130 / 8,646 / 5,155 / 9,453 |
| present in some builds only | 55 | 2,057 / 2,061 / 4,945 / 1,642 |

Line by line inside the `%if`'d routines too, the bytes of lines with the
same source and length are **20,834 in all four builds (74% of a build),
24,910 in the three non-planar builds (89%), and 26,150-26,179 for any pair
of them (93%)**. The byte diff's 40-48% in long common runs undercounts
because nearly every common routine names an address that moved.

What assembles differently, and why:

- **The pixel walks and span cores**: `r3_lapc` (the unrolled line walks:
  2,650 / 2,232 / 264 / 2,996 bytes) and `r3_rnext` (the raster cores: 1,185
  / 1,185 / 169 / 1,276); the planar build has its own `r3_linep` (3,648),
  `r3p_patch` (551) and `r3_spanpl` (158) instead. These are the format.
- **The ink and dot tables** (`rr_ink_*`, `rr_dot_*`, `rr_wht_*`,
  `rr_whf_*`): 96-384 bytes each, one format's set per build.
- **The self-patch table** `r3_sites` (591-831 bytes): the same SHAPE in
  every build but every entry an address, so it differs everywhere.
- **Page handling**: `r3_pclear`, `r3_pbeg`, `r3_pend`, `r3_hswap` (planar
  and the lone Hercules), `r3_hgeom`, `r3_hrow`, `r3_hlset`, `r3_hstup/dn`
  (the lone Hercules); **the dirty list** `r3_dirty`, `r3_dirtys`,
  `r3_dlist`, `r3_pair*`, `r3_put*` (the two COMPOSE builds only).
- **Geometry and per-object set-up with a format branch inside**:
  `r3_setgeom1` (751 / 753 / 562 / 668), `r3_drawob0`, `r3_fdone`,
  `r3_marker`, `r3_mkdraw`, `r3_line`, `r3_iltab` / `r3_lctab` (interlace),
  `r3_fillbox`, `r3_dpoly` - mostly common lines around a few `%if`s.

### 2.2 The four schemes, measured

All four keep the slot holding exactly the image nasm assembled, so the frame
runs the same code at the same addresses: **no draw-time cost in any of
them**. Bytes are packed bytes on the disk; the base is `rr3dh` (the owner's
5150 runs it: Hercules beside a CGA, docs/FIELD-MACHINES.md).

| scheme | R3D x4 on disk | saved | guest code | door cost (predicted, 4.77 MHz) | risk |
|---|---:|---:|---|---|---|
| today: four separate LZ4 parts | 88,027 | - | - | - | - |
| **(a)=(d) one build whole + a listing-aligned DELTA per other build** | **39,995** | **48,032** | about 100-150 bytes of spine: read the base into scratch, the delta into the slot as today, one add pass | +1.0-1.4 s, first door, three machines; 0 on the base machine | low: the host proves the round trip every build |
| (c) one LZ4 stream with the base as DICTIONARY | 51,285 | 36,742 | a dictionary-aware LZ4 decoder in the package (OSAPI_DECOMP has none), ~150 bytes | as (d), +0.2 s more reads | low-medium |
| (b) common code POSITION-IDENTICAL, adapter code after, the prefix a shared part | ~47,000-50,000 (predicted) | ~38-41KB | the four builds' source re-laid; calls from common code into format code through fixed addresses, patched at INIT to stay free at draw time; two part reads a load | +0.4-0.8 s | high: a re-layout of 7,558 lines with 154 `%if`s, in the module others are working in |
| LZB instead of LZ4 for every part (for comparison) | 79,308 | 8,719 (24,693 over the whole file) | none (the kernel decodes LZB) | about +5 s on every first door (207 against 50.6 cycles an output byte, ~160KB expanded) | low, but slow |

**(d) in detail** - measured on the built images, `apply(delta, runs, base)
== build` asserted for each:

| build | runs | bytes covered by a run | delta (LZ4) + control | alone today | saved |
|---|---:|---:|---:|---:|---:|
| `rr3dc` against `rr3dh` | 46 | 26,259 of 27,765 | 4,390 + 276 = **4,666** | 22,265 | 17,599 |
| `rr3dp` against `rr3dh` | 74 | 20,905 of 27,230 | 6,540 + 444 = **6,984** | 21,196 | 14,212 |
| `rr3dk` against `rr3dh` | 140 | 26,150 of 28,201 | 5,050 + 840 = **5,890** | 22,111 | 16,221 |

How it is made: the host aligns the two LISTINGS line by line (same source
text, same length: the alignment bsdiff's search tries to discover, handed
over by the assembler), and writes the delta in the TARGET's order - every
byte under an aligned run is target minus base (mod 256; mostly 0 or one
repeated address step, which is what packs), every other byte the target's
own. The control is (target offset, base offset, length) per run, 6 bytes
(a smaller coding is easy; it is 2-3% of the delta). Subtraction beats XOR
by about 1KB a build (XOR: 5,593 / 8,105 / 7,519). Base `rr3dc` instead of
`rr3dh` gives 41,475 - within 1.5KB, so the base is chosen by WHO should pay
nothing, not by bytes.

On the guest: `op_into` reads the base part into scratch (29,781 bytes with
the loader's room), then the delta part into slot W2 exactly as a module part
is read today (it IS one: an LZ4 stream as long as the image), then walks the
runs adding the base's bytes - about 26KB at 45-60 cycles a byte, 0.25-0.35
s - and only then checks the header and calls INIT as now. Counting the
work against SPEC 2.3's door reads (~10 sectors per `int 13h`, ~0.4 s each):
the base part replaces the build's own part byte for byte in size, so the
extra disk is the delta part, 5-7KB, one or two calls (0.4-0.8 s); the extra
CPU is the base's LZ4 decode (28,245 x 50.6 cycles, 0.30 s) and the add pass.
**+1.0-1.4 s on the first door** (12.2-12.5 s today) on CGA, VGA/EGA and a
lone Hercules; nothing on a Hercules beside a colour card. Later doors
cost nothing: R3D is PIN, resident in W2 since `RR_ABI` 36. The scratch is
free today: the module cache's row 0 (38KB) is empty when R3D, second in the
fill's order, is read - at the first door and at a door after the window
moved display, the only two that read R3D. (If row 0 goes - section 3 - the
scratch must come from elsewhere: 3.4.)

On kern_mega nothing differs: the base and the slot are two claims (two
selectors), and the add pass touches each through its segment register.

**Why (d) and not (b)**: (b) buys about the same bytes and costs a re-layout
of the renderer, a fixed-address discipline every later change must keep,
and either a jump per call into format code (15 cycles on the 8088, in the
span loops: refused by the no-draw-cost rule) or one more patched-site class
in `r3_sites`. (d) needs no change to `rr3d.asm` at all, and every later
R3D feature costs its packed bytes ONCE plus a few hundred bytes of delta
growth in the other three, instead of four times. A Tier B fifth build
(Phase 7) would cost ~6-8KB rather than ~21KB.

### 2.3 The same analysis, applied to the rest

| set | today | as base + deltas (MEASURED, round trip exact) | saved | note |
|---|---:|---:|---:|---|
| VID x3 (`rrvid` base; VIDC, VP deltas) | 21,806 | 7,329 + 2,560 + 3,921 = **13,810** | **7,996** | VP is its own source sharing `rrvidhud.inc`: 5,508 of its 8,181 bytes align. Scratch: COMPOSE (16KB, idle at a door). +0.4-0.6 s on a CGA or VGA first door, predicted |
| composers x2 (`rrckl` base; `rrckh` delta) | 14,166 | 6,174 + 6,456 = 12,630 | 1,536 | the ops differ by layout, only the code aligns: not worth a door read |
| SCR with NAV as an LZ4 dictionary | 13,567 | 10,704 | 2,863 | two sources sharing `rrnav.inc` (2,085 bytes of tables) and `rrnavm.inc`; NAV is always cached first, so it could serve |
| R3D, VID and composer together | 124,000 | 66,435 | **57,564** | **about 56 clusters**: 220 -> ~164 of 354 |

The cockpit ART (section 1) is already stored as base plus overwrites; its
remaining lever would be LZB for the data parts alone (ART, TEXT, PROPS and
the composers: 4,691 bytes for about +1.0 s of decode a first door, and a
per-row format the parts table does not have today: `OP_T_FMT` is the
table's).

## 3. The module cache: what is in it, when, and twice

### 3.1 What it holds (MEASURED by the gate, every machine the same)

`rrbudget.py` derives two rows: **row 0, 38KB: NAV 20,001 + SCR 16,131 +
DBG 2,214 (38,384 in paragraphs); row 1, 12KB: STN 11,934 (11,936)**, 98.3%
full, on all four machines. The PIN modules (VID or its alternate, FLT, SND,
SHL, R3D's build) live only in their slots. The cockpit composer is not a
module and is never cached: it is read at a door into slot M4.

### 3.2 A session, door by door (from the spine's mode table and `rr_cfill`)

| moment | read from disk | copied cache -> slot | held twice afterwards |
|---|---|---|---|
| **first door** (Enter at the window -> title) | 9 module parts: this machine's VID and R3D, FLT, SND, SHL into their slots; DBG, NAV, SCR, STN into their slot (the read buffer) and copied to the cache; then ART, TEXT, PROPS, and the composer into M4 | - | nothing loaded but the PIN modules |
| title, Skirmish setup, a Skirmish fight, result, demo | none (the rows name M2-M4 "leave as is") | none | nothing (S's scan loads SCR: +16,131) |
| **NEW RUN / CONTINUE -> SYSTEM** | none | NAV -> M2, SCR -> M3 (36KB of `rep movsw`, ~0.1 s); the composer runs at the mode set from M4 | **NAV + SCR: 36,132 bytes** |
| flight, jump, lane, map (M), galaxy (G), dock, panel | none | none (same rows) | 36,132 |
| **inventory (I) or station** | none | STN -> M4 (the composer in M4 is overwritten) | **+ STN: 48,066** |
| Shift+F10 | none | DBG -> X1 | **+ DBG: 50,280** |
| death -> result -> title | none | none (NAV stays in M2) | 36,132-50,280 |
| a ship change (new run with another ship, a ship bought) | the composer: a RETURN DOOR when STN had taken M4 (~3-4 s) | | |
| window moved to another display | the cache emptied and refilled, the new alternates read | | |

**Nothing is ever evicted in a real session**: the rows are derived to hold
every KEEP module of every machine (REGULUS-SPEC 7.4: "no spare is kept ...
a miss is never the price of growth"). An eviction happens only when a test
asks (`RRMB_EVICT`) or the window changes display. So the cache never trades
RAM for disk reads; **it is a second copy of four modules, 50KB**, and its
one job - no load inside the bracket reads the disk - would be done as well
by each module's own slot.

### 3.3 The options (RAM MEASURED from the gate's table; door times PREDICTED)

| option | RAM saved | door cost | what it needs | risk |
|---|---:|---|---|---|
| **(b) NAV, SCR, DBG become PIN** in their own slots M2, M3, X1 (cache row 0 goes) | **38KB** (claim 292 -> 254) | none; each SYSTEM entry and the first door skip a 36-38KB copy (~0.1 s faster) | `rr_mdir`'s class byte x3; `rrbudget.py`'s rows follow; `t_regulus_budget`; `regulusmods`, which uses NAV as its KEEP example, re-pointed at STN | low: **none of NAV, SCR, STN, DBG writes into its own image by a fixed address** (their listings, direct and indexed: 0, 0, 0, 0 places, where VID has 14, SND 10, FLT 2); a write through a pointer register is what `regulusmods`' PIN-image check would catch |
| (a) KEEP modules run IN PLACE in the cache | the same 38-50KB | none | bss and the loader's room in the rows (+8.9KB: NAV 97, SCR 1,668, STN 4,157 and DBG 1,473 of bss, and 1,536), and the INIT rule above | it is (b) under another name, with a row that moves under a resident module: (b) is simpler |
| STN PIN too (cache row 1 goes) | 12KB, but the composer then needs a home: its own ~15KB slot (a net LOSS of ~3KB), or it evicts STN and the next HOLD is a return door (~3-4 s once per ship change: net 12KB) | see left | the composer's slot, or the door's re-read | low |
| (c) SHL split: a flight part (keys, notes, result, F9's black box) PIN, the front screen KEEP sharing a slot with NAV/SCR | ~15-18KB (PREDICTED: the front screen's routines are about 60% of SHL's 17.5KB image and most of its page bss) | a door with a disk read at every title <-> run crossing (~3-4 s) | the split, in `rrshl.asm` (being edited) | medium; not now |
| (d) DBG out of release builds (a knob) | 6KB (slot X1 4KB + its cache copy) and 2KB of disk | none | a build knob | owner's call: it is a feature |
| X2 retired (no REC module exists) | 1KB | none | a carve row | none |
| COMPOSE sized per machine (SPEC 2.2.1) | 15KB of free heap on VGA, EGA and a lone Hercules; nothing under the ceiling | a refusal possible at a later door | ~60-100 spine bytes | as 2.2.1 |

**The principle for the modules still to come** (OUT, GAL beside SHL in M1;
MIS beside NAV in M2, REGULUS-SPEC 7.4 and the plan): sharing a slot and
keeping every sharer in the cache costs the SLOT (the largest sharer) PLUS
every sharer's IMAGE again, which is always more than a slot each. A cache
pays only when it is allowed to be SMALLER than the set it serves - that is,
when a miss and its return door are accepted. Until the owner wants that
trade, a new module should get its own slot as PIN; making SHL KEEP to share
M1 with OUT and GAL would put ~31KB more into the cache (PREDICTED).

### 3.4 How (b) and the renderer deltas meet

The delta scheme wants 29,781 bytes of scratch at the doors that read R3D;
today that is cache row 0, which (b) removes. Two ways out: grow slot M2 to
30KB (+8KB; M2 is empty at the first door, before NAV is read, and at the
rare display-change door NAV would be read again) - (b) then nets **30KB**;
or read the base into slot M1 grown by 1.2KB (SHL is read after R3D at the
first door; a display change re-reads SHL). Either is a few lines of the
fill; neither moves any module's source.

## 4. RAM: the forecast

**Today** (MEASURED, `make regulus`): slots 173KB (V 13, W1 19, W2 42, M1
28, S 10, X1 4, X2 1, M2 22, M3 18, M4 16), shared segments 69 (STATE 10,
SCENE 2, COMPOSE 16, TABLES 8 - full, MODELS 33 - full), cache 50: **launch
claim 292 + spine 16 = 308KB of 454**, 146KB of headroom. R3D's `rr3dk` at
42,137 bytes of image + bss is past the 40KB WATCH line.

**The plan's remainder** (PREDICTED; the plans' own byte predictions where
they give them, analogues where they do not, every KEEP byte counted twice
as the cache holds it):

| what | KB | basis |
|---|---:|---|
| ships plan H5-H7: SHL +3.1, the spine's file image +4.6 bss and +0.25 code | +8 | SHIPS-PLAN 4.3 |
| weapons A0-A6 and the utilities: FLT +1.5; STN +3.0 (x2); NAV, SCR +0.4 (x2); VID +0.04 | +8 | WEAPONS-PLAN 6.2, 8.7, 10.6 |
| fuel F1, F2 | +1.5 | WEAPONS-PLAN 10.6 |
| Phase 4b: OUT and GAL in M1 beside SHL, SHL turned KEEP (as REGULUS-SPEC 7.4 plans it) | +31 (as planned) / +16 (own slots) | images ~8 and ~6KB guessed, SHL 17.5 |
| Phase 5: MIS beside NAV in M2 | +10 (cached) / +10 (own slot) | an interpreter ~8-10KB |
| pilots: TABLES (full: the ART 6,303 for 2 pilots) to hold ~14 pilots' portraits for one adapter, up to 796 bytes each, and their lines | +8 to +12 | `rrface.py --sizes` |
| ship models past the PROPS window's ~2.6KB of room | +4 | PROPS' 583 bytes a model |
| music | +5 | SND 8.2KB for 11 pieces |
| ordinary growth of today's modules (R3D grew 21% between `RR_ABI` 11 and 34) | +22 | 10% of slots and cache |
| **total, as planned** | **about +100-110** | **-> 410-420KB of 454** |
| total with (b) and own slots for OUT, GAL, MIS | about +85-95, less 38 | **-> 355-365KB of 454** |

**The on-foot mode** (the assumption given: renderer + simulation 60-80KB
resident, plus its own art). In a slot of its own it adds 70-100KB: on the
plan as it stands that is 480-520KB, **over** the ceiling; with (b) and own
slots for the new modules it is **425-465KB, at the ceiling**. Swapped into
W1 + W2 (61KB today) as their alternate it adds only what exceeds 61KB, so
it **fits either way** - but then R3D and FLT are not resident when the
player walks back to the ship, and the return to space is a return door that
reads ~35KB of parts (~4-5 s, and the program disk must be in the drive). Its
own slot costs RAM and saves that door; the swap costs a door and saves RAM.

**The smallest machine** (PREDICTED from the arena MartyPC's 640KB machines
measured, 544-546KB, i.e. ~95KB below the heap, and no driver): the game
needs 308KB of free heap today, so **a 512KB machine runs it** (~417KB),
**a 384KB machine does not** (~289KB, 19KB short) and would after (b)
(270KB); **there is no 256KB story** (~161KB free) without a different game:
Skirmish alone needs about 180KB (the spine, V, W1, W2, S, a flight part of
SHL and the shared segments).

## 5. The disk: the forecast

PREDICTED packed bytes, at the packing measured in section 1 (code 0.80,
text 0.68, faces 0.57-0.64, models 0.70):

| feature (plan) | raw | packed | basis |
|---|---:|---:|---|
| weapons A0-A6, utilities: code in FLT, STN, NAV, SCR, VID; the OUTFIT topic (4.6KB of text) | 9.5KB | 7KB | WEAPONS-PLAN 6.2, 6.3, 8.7 |
| fuel F1, F2: code, a tanker and a gas cloud | 3.3KB | 2.5KB | WEAPONS-PLAN 10.6, 12.2 |
| ships H5-H7: SHL +3.1KB; topics TUTOR, STORY, SHIPS, STATION (~10KB of text) | 13.4KB | 9KB | SHIPS-PLAN 4.2, 4.3 |
| the eight player hulls being wired | 4.6KB | 3KB | PROPS: 583 bytes a model |
| Phase 4b: market, outfitting, economy, factions (OUT, GAL, STN growth; FACTION text) | 16KB | 12KB | STN (12KB) as the yardstick |
| pilots: ~12 more (6 factions x 1-2, the backstory picks), portraits at 1,720 bytes a pilot for three adapters; a TAUNT topic | 23.6KB | 14KB | `rrface.py --sizes`; ART packs to 57% |
| pods, salvage, towing | 1.5KB | 1.2KB | |
| Phase 5: MIS and its mission and story topics (a topic is at most 8,704 bytes) | 28KB | 20KB | two to three topics |
| music: 6-10 more pieces | 5KB | 4KB | SND |
| Phase 6: the meta store's screens, one or two more demos (2,263 bytes a recording) | 6KB | 4.5KB | |
| Phase 7, Tier B: a fifth R3D build | 28KB | 21KB, or ~6-8KB as a delta | section 2 |
| ordinary growth of today's code, 10% | 25KB | 20KB | |
| **subtotal, without the on-foot mode** | | **~118KB** (~104KB with Tier B as a delta) | |
| the on-foot mode: renderer, simulation, its art | | **40-70KB** | Wire Arena's renderer part is a 63KB image (35KB of it zero fill) packing to 17.4KB, the whole package 59.7KB with its networking |
| the player's own files on the game disk: the run's save (~4.6KB once slots land), options, F9's recordings | | 10-20KB | |

Against 354 clusters (216 today for the file, 2 for the folders):

| | without the on-foot mode | with it |
|---|---|---|
| as packed today | 216 + 118 + 2 + 10-20 = **346-356: full** | **386-426: does not fit** |
| R3D and VID as deltas (-56KB), Tier B as a delta | 160 + 104 + 2 + 10-20 = **276-286: ~70 clusters spare** | **316-356: fits only if the mode stays near 40-50KB** |
| 720KB disk (713 clusters) | fits, ~360 spare | fits, ~290-330 spare |
| 1.2MB, 1.44MB | fits, over 1MB spare | fits |

**What does and does not fit on one 360KB disk**: the plan without the
on-foot mode fits only with the renderer deltas (or with nothing growing past
its estimate, which has never happened); the plan WITH it does not fit as
packed today and fits only marginally with the deltas. **360KB is the only
geometry under pressure** - every other disk holds the whole plan with room.

**A two-disk 360KB set** (the shape SPEC.md 24.4 set for the media disk: one
subject per disk, a swap at a natural pause). The game reads the disk only at
DOORS (REGULUS-SPEC 7.4: no load inside the bracket reads it), and with RAM
holding every module after the first door, the program disk is needed again
only for a return door, a ship change's composer, a topic and the saves. So:

- **Disk 1, REGULUS.O88**: the spine, every module, the ART, TEXT and PROPS
  a flight needs, the composers - today's file, with the renderer deltas
  ~160KB - and the saves (`SYSTEM\APPDATA` is the game's OWN volume, so the
  saves must stay here).
- **Disk 2, a data file** (the plan's 13 already foresaw `*.RRD` packs: a
  second file whose parts `op_into` reads by name - it already takes the
  file's name): the TOPICS that are not flight (tutorial, story, missions,
  factions), the portraits beyond the starting set, the music beyond the
  core, and the on-foot mode. Each is read at a door that is a natural pause
  (a mission briefing, a station, stepping out of the ship), K5's prompt
  saying WHICH disk ("Insert Regulus disk 2").
- **What it costs**: a save made while disk 2 is in the drive must wait for
  (or prompt for) disk 1; a single-drive 5150 swaps at every such door; and
  K5 has never been run with a disk really out (REGULUS-PLAN *Owed*).

## 6. Ranked recommendations

| # | change | disk saved | RAM saved | cost | risk | now, without disturbing the agents in flight? |
|---|---|---:|---:|---|---|---|
| 1 | **R3D's three other builds as listing-aligned deltas** against `rr3dh` | **48.0KB** | 0 (uses the door's free cache row) | a host tool (~150 lines, reading the listings `rrsites.py` already reads) that also proves the round trip; ~100-150 spine bytes in the fill; +1.0-1.4 s on three machines' FIRST door | low | **yes**: no renderer source changes; the spine's fill, the Makefile's R3D rule and a new tool |
| 2 | **NAV, SCR, DBG PIN** in their own slots, cache row 0 gone | 0 | **38KB** (30KB if row 0's room is kept for #1's scratch) | 3 class bytes, the gate's model, `t_regulus_budget`, `regulusmods` re-pointed to STN; doors ~0.1 s faster | low (no self-writes measured; the PIN-image row proves it) | **yes**: the spine's directory, `rrbudget.py`, two tests |
| 3 | **VID's two other builds as deltas** against `rrvid` | **8.0KB** | 0 (COMPOSE is the scratch) | the same tool and fill path as #1; +0.4-0.6 s on a CGA or VGA first door | low | yes for the mechanism; the VID files are being edited, but nothing in them changes |
| 4 | **New modules get their own slots** (OUT, GAL, MIS), SHL stays PIN | 0 | ~15KB against the plan as written | a rule in REGULUS-SPEC 7.4 | none | yes: it is a decision, not code |
| 5 | **Any later R3D build (Tier B) as a delta** | ~14KB against a whole build | 0 | follows from #1 | low | when it comes |
| 6 | X2 retired; DBG behind a release knob | 2KB (DBG) | 1KB / 6KB | small | low | owner's call on DBG |
| 7 | SCR packed with NAV as a dictionary | 2.9KB | 0 | a dictionary-aware decoder | low-medium | not worth it alone |
| 8 | LZB for the data parts (or for everything) | 4.7KB (24.7KB) | 0 | +1.0 s (+5 s) every first door; a per-row format | low | only if the disk is still short after #1 and #3 |
| 9 | STN PIN, the composer elsewhere | 0 | 0-12KB | a slot or a return door per ship change | low | after the station work settles |
| 10 | SHL split into flight and front-screen parts | 0 | 15-18KB | a disk read at every title-run crossing; `rrshl.asm` is being edited | medium | no |
| 11 | COMPOSE per machine (2.2.1) | 0 | 15KB free heap on three machines, none under the ceiling | as 2.2.1 | low | no need yet |

**#1 + #3 take the file from 220 to about 164 clusters** (-56KB), enough to
carry the plan without the on-foot mode on one 360KB disk with ~70 clusters
to spare. **#2 takes the launch claim from 308 to 270KB** (or 278 with #1's
scratch kept), which also makes a 384KB machine possible and leaves room for
an on-foot mode in a slot of its own.

## 7. Measured, and predicted

MEASURED (host, this tree): every raw and packed byte in sections 1 and 2;
the listing comparison (routine and line classes); the delta, dictionary and
LZB experiments, each delta's round trip byte for byte; the cockpit streams'
packing; the gate's slot, segment and cache table and its per-machine cache
contents; the four modules' self-writes (none by a fixed address); the
cluster counts of all four geometries. The R3D (b) figure is the common
routines' packed size, not a built layout.

PREDICTED: every door time (from instruction counts and SPEC 2.3/7.4's
measured reads; no emulator was run); every forecast byte in sections 4 and 5
(the plans' own estimates where they have them, the named analogues where
not); the smallest-machine arena; the SHL split's size; the scheme (b) row.

Not done: no change committed but this report; no door timed on MartyPC; the
`regulusmods` proof of #2 not run (it needs the row re-pointed first).

## 8. Questions for the owner

1. **Do #1 (and #3)?** 48-56KB of disk for about a second on the first door
   of the machines that are not the base - and **which machine is the base**
   (the one that pays nothing): the Hercules beside a CGA, as on 5150 #1, is
   assumed here.
2. **Is the module cache to SAVE RAM or to avoid disk?** Today it only avoids
   disk, and costs 50KB doing it. #2 keeps the no-disk-in-the-bracket rule
   and gives back 38KB; a cache smaller than its set would save more RAM at
   the price of return doors.
3. **The on-foot mode: its own slot (RAM, no door) or swapped into W1+W2 (a
   return door reading ~35KB on the way back to the ship)?**
4. **Disks: a two-disk 360KB set, or 720KB as the smallest single disk for
   the full game** (the 360KB disk carrying the space game alone)? If two,
   where do the saves live while disk 2 is in the drive?
5. **DBG in a release build** - a feature, or a developer's tool behind a
   knob?
