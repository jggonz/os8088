# Regulus Run: the shared-RAM plan - what is held twice, and how each copy goes

Started 2026-12-10 on `1bfcf11b4` (`RR_ABI` 143, the branch
`claude/space-combat-sim-plan-ghcnlx`). This is a plan: it records what
was measured, what each copy would cost to remove, and what the owner has
to decide. It is not the contract; `docs/REGULUS-SPEC.md` is, and every
wave below writes its SPEC section before its code.

It answers the owner, 2026-12-10: *"A previous session finished the
'everything' part. This should allow moving duplicated in-RAM data together
and letting both segments share it. The previous session said this was
worth about 10K RAM at no disk cost (the duplicated data on disk mostly
already gets compressed away). Make a plan for this."*

**How the numbers were taken.** `make BUILD=<scratch> regulus` on this
tree (the build's own `rrbudget` table, below), then every resident module's
NASM listing read back: each emitted byte is charged to the innermost
`%include` it came from and to the label above it, `times`/`incbin` counted
by their counts, and each module's total checked equal to its image size
(all eight modules and the four R3D builds agree to the byte; STC's FRONT is
a NOBITS section and is counted as no bytes there). A copy is "held twice"
when the same label of the same include is emitted into two modules that are
resident together; the second and later copies are the cost. A second,
independent method looked for runs of 48+ identical bytes (runs of one byte
value skipped) between every pair of images and data members one CGA
machine holds, as the RAM audit did. **MEASURED** below means one of those
two; **ESTIMATED** means arithmetic on measured parts for a change not yet
built; **PREDICTED** means a time from the house per-operation costs. No
emulator was run.

## 0. What changed since the audit

The RAM audit (`docs/reports/REGULUS-RAM-AUDIT-2026-12-08.md`, A.5, at
`RR_ABI` 115) counted ~9.7KB of source held twice. Since then:

- **THE STATION CORE** (REGULUS-SPEC 19.13.3, `RR_ABI` 124) took the
  station's CODE out of STN and TLK into STC, once - 6KB. What it left
  twice is THE FRONT: the core's tables, read through the caller's DS, and
  bss part A, laid in STN and TLK alike. The audit's `rrderive.inc` and
  `rrintel.inc` rows moved with it.
- **THE EVERYTHING PART** (REGULUS-SPEC 7.6, `RR_ABI` 135) put every module
  in one LZB stream. Two consequences for this plan: the disk no longer
  charges much for a source assembled twice (below, 4), and **19.13.2's
  first reason for splitting TLK out of STN - the shell half in two reads -
  no longer exists**: there are no groups any more.
- The tree grew: the launch claim is now **416KB + the spine 18 = 434KB of
  the 454KB ceiling, 20KB of headroom** (MEASURED, `make regulus`), against
  46KB at the audit. The audit's B6 (NAV and SCR as one module) is now
  refused by arithmetic: 31,922 + 30,334 bytes less ~3.3KB of duplicates is
  ~58.9KB of a 64KB segment.

The slots today (MEASURED, `rrbudget`, image + bss = need, carve in KB):

| slot | module | image | bss | need | carve | idle |
|---|---|---:|---:|---:|---:|---:|
| W1 | FLT | 25,180 | 516 | 25,696 | 26 | 928 |
| M2 | NAV | 31,767 | 155 | 31,922 | 32 | 846 |
| M3 | SCR | 28,194 | 2,140 | 30,334 | 30 | 386 |
| M1 | SHL | 33,144 | 12,915 | 46,059 | 45 (WATCH) | 21 |
| M4 | STN | 31,395 | 8,170 | 39,565 | 39 | 371 |
| M5 | TLK | 17,524 | 168 | 17,692 | 18 | 740 |
| M6 | STC | 7,213 | 0 | 7,213 | 8 | 979 |
| S | SND | 8,247 | 329 | 8,576 | 9 | 640 |

The module block (W1 to S) is carved slot by slot, each rounded up to a KB
(211,968 bytes today). **Slots are carved in KB; this plan prices every
change in BYTES** (CLAUDE.md, "RUNGS ARE TEMPORARY"): a KB column is given
for the claim's arithmetic and is never the reason for a choice.

## 1. What is held twice today (MEASURED)

Every module in THE MODULE BLOCK is resident from the first door to the
window's close (7.6), and slots V and W2 hold one VID and one R3D build, so
every pair below is co-resident on every machine.

| include | held in (bytes each) | second+ copies cost | what it is |
|---|---|---:|---|
| `rrstcf.inc` part A | STN 2,255, TLK 2,255 | **2,255** | the core's bss part A, zeros in both images (19.13.3) |
| `rrstn.inc` (first part) | STN 3,637, TLK 1,895 | **1,895** | the station's generated tables: `stn_items` 1,060, `stn_stats` 384, `stn_classes` 328, ... |
| `rrsim.inc` | FLT 2,452, SHL 1,844 | **1,844** | the class presets `fs_pship0-7`/`fs_eship0-21` (1,440), `fs_atab` 252, `fx_dir` 48, ... |
| `rrnav.inc` | NAV 2,454, SCR 1,893 | **1,609** | `nv_cosq` 514, `nv_ease` 514, `nv_rbody` 264, strings 271, small tables 46 (SCR's own 284 are not shared) |
| `rrarms.inc` | FLT 648, STN 1,165, TLK 1,165 | **1,393** | `rrw_rec` 228 three times; `rru_row`/`rrw_row`/`rrc_fit` 937 in STN and TLK |
| `rrmsnc.inc` | NAV 643, SCR 409, STN 285, TLK 1,570 | **1,295** | the missions' shared routines (`ms_load`, `ms_end`, `ms_ram`, ...) |
| `rrderive.inc` | FLT 1,069, SHL 72, STC 1,142 | **1,141** | the derived ship: FLT's whole copy of STC's, SHL's `rd_reprieve` |
| `rrnavm.inc` | NAV 1,086, SCR 1,086 | **1,086** | the shared arithmetic (18 routines, all code) |
| `rrstncd.inc` | STN 967, TLK 967 | **967** | the core's own tables and words (`st_e16l/h` 512, ...) |
| `rrdtab.inc` | FLT 190, SHL 190, STN 152, TLK 152 | **494** | the derivation's tables, four times |
| `rrnamet.inc` + `rrname.inc` | NAV 669, SHL 611 | **611** | `rg_name` and its tables (18.6) |
| `rrstnrec.inc` | NAV, SCR, STC 106 each | **212** | `sr_find`, `sr_make` |
| `rrfuel.inc` | NAV 188, SCR 188 | **188** | jump fuel's stock |
| `rrhops.inc` | NAV 136, TLK 136 | **136** | |
| `rrintel.inc` | SCR 930, TLK 1,056 | **108** | only `in_sent` is common |
| `rrgeom.inc` | NAV, SCR, R3D 54 each | **108** | |
| `rrsitet.inc` | NAV 259, SCR 256, TLK 94 | **94** | `si_iwords` |
| **total** | | **15,436** | (plus 251 of `rrstcx.inc` thunks in STN and TLK: each caller's own, not a duplicate) |

The total is an UPPER bound in one respect: a label emitted under different
conditionals in two modules (`ms_end` is 129 bytes in NAV, 103 in SCR) is
counted as shared. The identical-run search is the LOWER bound, because
code that names an address differs byte-wise between two modules: STN/TLK
4,333 bytes of identical runs, NAV/SCR 3,212, FLT/SHL 2,082, FLT with
STN/TLK/STC 769/769/740, SHL with STN/TLK 596 each, SCR/TLK 784, everything
else under 500 a pair.

**Held FOUR times**: the eight player classes' stock stat blocks are
`fs_pship0-7` in FLT and SHL and `stn_stats` (the same 384 bytes) in STN and
TLK; `rrdtab.inc` is in the same four.

**In the data** (MEASURED): the cargo pod's model, **559 bytes**, is still
in R3D's own models (`RRMDL_POD`) and in the PROPS as id 29. Nothing
generated names prop 29 (every pod is `MDL_POD` = 4, R3D's own,
`tools/rrsite.py`); `tools/rrexact.py` renders every prop id, 29 included,
as a model-exactness check. Under 100 bytes otherwise: SCR/VIDC 198,
TLK/the low composer 179, STN/the low composer 159, NAV and SCR with the
TEXT 57 each - not worth a mechanism (4.6).

## 2. The mechanisms, priced

Four ways to hold a thing once, with what each costs on the 8088.

**(a) A shared DATA segment**, read with a segment override or by loading
ES. An override is one byte and, with its fetch, ~4-6 cycles a reference
on the 8088 (the fetch floor, PERFORMANCE.md Part 2); loading ES from the
context block (`mov es, [rr_ctx + RRC_x]`) is ~4 bytes and ~18 cycles, once
a routine. **Where a module already reads its tables through ES, moving
them costs nothing a reference**: NAV's tick and SCR run with DS = STATE and
ES = the module's own image (`rrnavm.inc`'s header), so `nv_cosq` and
`nv_ease` are read `[es:...]` today - 2.2's reason for leaving `rrnav.inc`
twice (an override in the tick) no longer describes the code. The real
costs of (a) are elsewhere: a new carve row rounds to a KB, the member must
come off the disk (section A of the everything part, decoded at the door),
and a POINTER THAT ESCAPES (a table address handed to a caller that reads
it DS-relative) has to carry its segment - 19.13.3 refused moving the
front's tables into STC for exactly that.

**(b) A far-called library in the STC style**: the code once, a jump table
of `call routine` / `retf` rows, a 5-byte thunk a routine in each caller,
a far pointer the spine writes at every rebind (`RRC_STC`, rule 4).
MEASURED in 19.13.3: **~36 us a crossing** at 4.77 MHz, so it belongs on
a screen's path (per row, per key) and never in a tick or a glyph loop.
Each library is a named exception to rule 2.

**(c) Merging the two modules** - one header, one verb table, one copy of
everything they shared, and the calls between them near. Costs segment room
(the 40KB WATCH) and undoes whatever the split bought.

**(d) Left twice**, because one of the above costs more than it saves or
puts a crossing in a hot loop.

## 3. Item by item

### S1. The station front: TLK's copy - **~7.1KB, ESTIMATED from MEASURED parts** - mechanism (c), TLK merged back into STN

TLK holds a full FRONT (4,179 bytes of tables: `rrstncd.inc` 967,
`rrstn.inc` 1,895, `rrarms.inc` 1,165, `rrdtab.inc` 152) and part A (2,255
zeros) because the core runs on its caller's DS and reads both at
`STC_F0`-relative offsets. TLK's own code names the front's tables twice and
part A 421 times (counted in the source); STN's own code 36 and 1,449.

- **(a) is refused**: part A is the callers' working state (1,870 references
  between them, plus 359 in the core), and 19.13.3 already measured that only
  26 bytes of the front's tables leave no pointer behind.
- **(b) is what we have**, and it is why the front is twice.
- **(c)**: one module, STN, with TLK's pages and talks as a screen of its
  own again. Gone: TLK's front and part A (6,434), its thunks (251) and far
  pointers (164 bss), its header and context block (80), its verb table, and
  the `rrmsnc.inc` routines STN and TLK both carry (285). The core stays in
  STC, far-called by one caller (STN + TLK + STC together would be ~56.6KB in
  one segment: refused).
  **Merged need ~50,100 bytes** (39,565 + 17,692 less ~7,150): slot M4 39 + M5
  18 = 57KB of carve becomes ~49-50KB. The module is then **~49KB of its
  64KB - past the 40KB WATCH**, with ~14KB for the missions, encounters and
  trade that 19.13.2 named as its second reason. That is the owner's call
  (O1).
- No time changes: TLK's calls into the core stay far calls; the messages
  between STN and TLK become near calls or disappear.

### N1. NAV's arithmetic for SCR - **~2.2KB, ESTIMATED** - mechanism (b), NAV the library, SCR the caller

SCR carries `rrnavm.inc` (1,086) for the map's range, jump time and risk
and a scan's range and danger, and with it the tables only those routines
read (`nv_cosq`, `nv_ease`, `nv_rbody`, `nv_kclass`, `nv_jamt`,
`nv_jstock`, `nv_nebt`: 1,338; SCR's own code names none of them), plus
`rrfuel.inc` (188) and `rrstnrec.inc` (106). 2,718 bytes.

- **NAV keeps its copy, near, and NAV's tick does not change by an
  instruction** - which is the owner's bar for the tick (2.2). SCR's copy
  goes: SCR far-calls NAV through a jump table in NAV.
- **The contract** is `rrnavm.inc`'s own: DS = STATE, ES = the module whose
  tables are read. NAV's jump row sets ES to NAV's segment from a STATE word
  NAV writes when it binds (`NP_OWN` is the model; which of NAV's and SCR's
  segments `NP_OWN` holds while SCR runs must be settled first - a word of its
  own, `NV_SEGD`, is the safe form), calls the routine near, restores ES,
  `retf`. **A routine that writes through the caller's ES or returns a
  pointer into its tables stays duplicated** (`nv_sdec`'s buffer is the one
  to check); the wave lists each routine's verdict.
- Cost: 24 thunks in SCR (~120), their far pointers (~96 bss, or one dd and
  a slower dispatcher), NAV's rows (~240), `RRC_NAVL` in every context block
  (4 bytes a resident module: ~36). **Net ~2.2KB.** Time: ~36 us + ~4 us for
  ES a call, only on SCR's screens (the map, the scan), never in a frame of
  flight. Count the calls a map redraw makes in the wave (an `RRDB_CROSS`-
  style counter in SCR's emulation) before calling it cheap.
- SCR's strings from `rrnav.inc` (271) stay: SCR reads them DS-relative at
  ten sites and they are not worth a segment.
- Extensions on the same table, each ESTIMATED and each optional: STN's (or
  TLK's) `rrmsnc.inc` routines and `rrhops.inc` (~700 after S1); SHL's
  `rg_name` (611, but `rg_name` reads its tables DS-relative, so the row
  would swap DS as well - check before counting it).

### F1. FLT's derived ship - **~1.1KB, ESTIMATED** - mechanism: the spine sequences STN's derivation (rule 2 kept)

FLT assembles `rrderive.inc` (1,069) for two cold paths: `fl_shipin` at a
CONTINUE's setup, and `fl_derive` when the link asks (`RRSL_PSTAT` 2,
after SCR's pick-up or a breach). STC holds the same routines once already.
FLT cannot far-call STC (the core reads the front's tables through DS,
which FLT does not have), but the SPINE may call STN: a new STN verb,
DERIVE, which calls the core's `rd_derive` into STATE (`RRST_DSTAT` or
`FS_pstat` by its argument), run by the spine before FLT's setup at a
CONTINUE and after the frame that raised `RRSL_PSTAT` 2. FLT keeps `rrw_rec`
and whatever of `rrdtab.inc` its own code reads (190 at most).

- Risk: the second path moves the re-derive by one spine step. The black
  box replays ticks, so the wave proves the derived block is written before
  the next tick exactly as today (`t_regulus_save` holds the result to
  `rrship.derive_ship`).
- Cost: the verb (~40 bytes in STN), the spine's two calls (~30). Saves
  W1 ~1,000-1,200 bytes.

### H1. SHL's dead tables - **404 bytes, MEASURED** - not a share: never read

SHL includes all of `rrsim.inc` for the class presets (`sh_sel` reads
`fs_pship0`/`fs_eship0` and nothing else of it). `fs_atab` 252, `fx_dir` 48,
`fs_prof0-2` 51, `fs_lbump` 20, `fd_shard` 16, `fs_putil` 8, `fs_cargo`,
`fs_frad`, `fs_salv` 9 are assembled into SHL and named by no SHL source
line. `rrsim.py emit` already has one fence (`FSIM_NOAREAS`); a second
(`FSIM_PRESETS`: the presets alone) takes them out. Zero risk if a symbol
check proves no SHL code reaches them by arithmetic from `fs_pship0`.

### P1. The pod in the PROPS - **551 bytes, MEASURED** - data, (a) already: R3D's copy is the one

Prop 29's 559 bytes leave the PROPS; the directory keeps an 8-byte row of
length 0 (the ids are FIXED and contiguous, `tools/rrmodel.py`'s assert), so
an id naming it draws nothing. `tools/rrprops.py` refuses a system record
naming 29; `tools/rrexact.py` skips it as it skips R3D's own. MODELS 41,984
-> 41,425 used (MEASURED sizes); no carve row moves.

### H2. The class presets, four times - **~1.4-2.2KB, ESTIMATED** - (a), a COMMON segment: HELD, not planned

`fs_pship0-7` = `stn_stats` (384) in four modules, `fs_eship0-21` (1,056) in
FLT and SHL, `rrw_rec` (228) in three, `rrdtab.inc` in four. One read-only
COMMON member (section A, a carve row of its own or a tail of MODELS) would
hold them once. Against it: FLT reads the presets at a spawn DS-relative,
SHL hands `sh_sel`'s SI to stat-bar code, and the core reads `stn_stats`
through DS as `RD_STOCK` with pointers escaping - each site needs its
segment, and a new row rounds to a KB. Worth doing only after S1 and F1,
when two of the four copies are already gone; re-measure then (O4).

### Left twice (d)

`rrgeom.inc` (54 in NAV, SCR and every R3D: R3D's projection in its frame),
`rrintel.inc`'s `in_sent` (108), `rrsitet.inc`'s `si_iwords` (94), the
STN/TLK/SND/composer runs of under 200 bytes, SHL's `rd_reprieve` (72: a
far call for 72 bytes is a bad trade), and SCR's 271 bytes of NAV's
strings. Together under 1KB.

## 4. What it buys

| item | mechanism | bytes off the claim | slots it touches (carve today -> after) | status |
|---|---|---:|---|---|
| S1 TLK into STN | (c) | ~7,150 | M4 39 + M5 18 -> one ~49-50KB | ESTIMATED (parts MEASURED) |
| N1 NAV library for SCR | (b) | ~2,200 | M3 30 -> 28 | ESTIMATED |
| F1 derive via STN | spine | ~1,100 | W1 26 -> 25 | ESTIMATED |
| P1 the pod | (a) | 551 | MODELS (no row) | MEASURED |
| H1 SHL's dead tables | trim | 404 | M1 (no row; idle 21 -> 425) | MEASURED |
| **planned** | | **~11,400** | **carve ~-10 to -11KB: headroom 20 -> ~30KB** | |
| H2 COMMON | (a) | ~1,400-2,200 | | held (O4) |
| N1's extensions | (b) | ~700-1,300 | | optional |

**Disk** (MEASURED as an experiment, not a build): the eight module images
concatenated in block order pack to 120,243 bytes with `os88lz` LZB; with
EVERY second copy of section 1 cut out (15,436 bytes) they pack to 117,225:
**-3,018 bytes**. So the duplicates were NOT free on the disk - about a fifth
of them survived packing (code that names an address differs byte-wise) -
and the plan's subset should save ~2-2.5KB of `REGULUS.O88` (ESTIMATED),
plus ~270 packed bytes for the pod. Nothing grows the disk except N1's rows
and thunks (~400 bytes raw).

**Load time** (PREDICTED): THE IMAGE decodes at 50.6 cycles an output byte
(7.6.2); ~10.8KB fewer module bytes is ~550K cycles, **~115 ms off every
first door** at 4.77 MHz, and the read shrinks with the part.

**kern_mega**: no new segment in the planned waves. S1 is one module fewer
(one selector pair fewer); N1's far pointer is NAV's CODE selector in
`RRC_NAVL`, rewritten by `rr_bindall` at every rebind like `RRC_STC`, and its
row loads ES from a STATE word, so nothing is read through CS; a real-mode
bracket rebinds both. F1 is spine sequencing only. H2, if taken, is a carve
row like STATE: an LDT selector, in the context block, rebound with the rest.
`regulusmega` is each wave's kern_mega row, and all of kern_mega's sections
count (CLAUDE.md, "On kern_mega, RAM IS RAM": nothing here moves bytes
above 1MB and calls it a saving).

**`RR_ABI`**: every wave bumps it. S1: `RRM_TLK` retired (its id unused,
as `RRM_REC` was), slot M5 retired (`RR_NSLOT` 11 -> 10, M6 keeps its NAME
and moves down a number - the X2 precedent, 2), the mode rows, the debug
block's `RRDB_SLOTID` array a slot shorter, `rrstcchk.py` holding STN against
STC alone. N1: `RRC_NAVL` (`RRC_SIZE` 52 -> 56), NAV's jump table as a verb's
word (STC's verb 4 is the model). F1: STN's DERIVE verb. P1: the PROPS
directory's row 29 empty.

## 5. The waves

Ordered by bytes per unit of risk. Each wave writes its REGULUS-SPEC section
first (rule: SPEC before code), verifies on the HOST (`make` and `make
regulus` into a private tree, `rrbudget`'s table, `tools/rrstcchk.py`,
`kernsize` untouched), and NAMES its rows; the rows run once, as one
deduplicated soak union, after the last wave (CLAUDE.md, Testing), then
`test-full` once if the work reaches the integration branch as major work.

### Wave 0 - the instrument (no RAM)

- [ ] `tools/rrdups.py`: the listing attribution and the identical-run
      search of section 1, over a build tree; prints this plan's table.
- [ ] `tests/unit/t_regulus_dups.py` (soak, beside `t_regulus_budget`): a
      RATCHET on the held-twice total and on each include's second copies,
      turning one way, with a red arm (assemble SCR with `rrnavm.inc` after
      N1, or TLK's front back after S1) that must fail it. Measure its `secs`.
- Verify: its table equals section 1 on this tree; the red arm goes red.

### Wave 1 - the free ones (~955 bytes, MEASURED)

- [ ] H1: `rrsim.py emit`'s `FSIM_PRESETS` fence; SHL defines it. Prove by a
      symbol check that SHL's image names no fenced label.
- [ ] P1: prop 29 an empty directory row; `rrprops.py` refuses a record
      naming it; `rrexact.py` skips it.
- Rows: `t_regulus_budget` (M1's ratchet text), `t_regulus_model`,
  `regulusprops`, `regulusexact`, `regulus-newrun`, `regulus-title`,
  `regulus-pod`, `regulusmods`.

### Wave 2 - S1, if the owner says yes (O1) (~7.1KB)

- [ ] SPEC: 19.13.2 marked superseded (its first reason gone with 7.6),
      the merged module's section, 2's slot table, 3's exception narrowed to
      ONE caller.
- [ ] TLK's sources back into `rrstn.asm` as the PAGES screen; one FRONT,
      one part A; TLK's verbs become STN's FRAME dispatch; `rrstcx.inc` once.
- [ ] Slot M5 retired, `RR_NSLOT` 10, the mode rows, the debug block, DBG's
      slot row, `rrbudget`'s `CARVE`/`MBLOCK`.
- [ ] `rrstcchk.py` holds STN and STC; its TLK arm goes.
- Verify: `rrbudget` shows M4 ~49-50KB and the WATCH line for STN;
  claim and headroom quoted from the build.
- Rows: `t_regulus_stn`, `t_regulus_talk`, `t_regulus_budget` (M4/M5 ->
  M4; its red arm "TLK assembled with the core's source again" becomes the
  dups ratchet's), `t_regulus_delta`, `t_regulus_intel`, `t_regulus_msn`,
  `regulus-hold`, `regulus-hold-exact`, `regulus-arrival`, `regulus-talk`,
  `regulus-feast`, `regulus-dock`, `regulus-dockface`, `regulus-forms`,
  `regulus-intel`, `regulus-intel-sites`, `regulus-mission`,
  `regulus-mission-log`, `regulus-topic`, `regulus-gatehail`,
  `regulus-hail-arrival`, `regulus-intercept-hail`, `regulus-event`,
  `regulus-slots`, `regulusmods`, `regulusmods-debug`, `regulusflight`
  (the debug block), `regulusmega`.

### Wave 3 - N1 (~2.2KB)

- [ ] SPEC: rule 2's second named exception (NAV exports; SCR alone calls),
      `RRC_NAVL`, the jump table, `NV_SEGD`; each `rrnavm.inc` routine's
      verdict (exported / stays twice, and why).
- [ ] NAV's jump table and rows; SCR's thunks and `nvl_bind` at its FRAME's
      top (STC's `stc_bind` is the model); `rr_bindall` writes `RRC_NAVL`.
- [ ] A crossing counter in SCR's emulation: calls a map redraw and a scan
      make, priced at ~40 us each, written into the SPEC.
- Verify: NAV's image byte-identical in its tick routines (a listing diff of
  `nv_tick`'s cone), SCR -~2.7KB, M3's carve from the build.
- Rows: `t_regulus_nav`, `t_regulus_navmod`, `t_regulus_galmap`,
  `t_regulus_salv`, `regulusnav`, `regulusnavkeys`, `regulus-system`,
  `regulus-route`, `regulus-gal-map`, `regulus-gal-mapx`, `regulus-lane`,
  `regulus-salvage`, `regulus-pod`, `regulus-fuel`, `regulus-fuel-events`,
  `regulusframe` (must not move: the tick is untouched), `regulusmods`,
  `regulusmega`.

### Wave 4 - F1 (~1.1KB)

- [ ] SPEC: 12.7.13's "one source, assembled into both" becomes "STN's,
      sequenced by the spine for FLT"; the DERIVE verb; the two call points.
- [ ] FLT loses `rrderive.inc`; `fl_shipin` and `fl_derive` read the block
      STN wrote. The spine's CONTINUE path and its `RRSL_PSTAT` 2 step.
- Verify: `t_regulus_save` against `rrship.derive_ship` through STN's verb;
  a black-box replay byte-identical before and after.
- Rows: `t_regulus_save`, `t_regulus_ship`, `t_regulus_salv`,
  `regulus-save-exact`, `regulus-run-save`, `regulus-salvage`,
  `regulus-pod`, `regulus-dock`, `regulusflight`, `regulusexact`,
  `regulusmega`.

### After the last wave

- [ ] One soak union of the rows named above, then `test-full` once.
- [ ] `rrbudget`'s claim and headroom, `REGULUS.O88`'s size and clusters,
      and `t_regulus_dups`' total quoted from the build into this plan and
      REGULUS-SPEC 2.
- [ ] H2 re-measured against what is then left (O4).

## 6. Open decisions for the owner

- **O1 - merge TLK back into STN?** ~7.1KB, the largest item by far, but it
  undoes 19.13.2 and leaves STN ~49KB of a 64KB segment (WATCH). The split's
  disk reason is gone (7.6); its growth reason is not. The alternative that
  keeps the split - the front's tables into STC, every escaping pointer made
  segment-aware - saves ~4.1KB at high risk and is not recommended.
- **O2 - a second exception to rule 2 (NAV a library for SCR)?** ~2.2KB, no
  change to the tick, ~40 us a call on SCR's screens.
- **O3 - FLT's derivation done by STN, sequenced by the spine?** ~1.1KB;
  changes when a re-derive happens by one spine step.
- **O4 - a COMMON read-only segment for the class presets (H2)?** Held until
  S1 and F1 have landed; re-measured then.
- **O5 - the held-twice ratchet (`t_regulus_dups`)** as a soak row.
