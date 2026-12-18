# Regulus Run: the shared-RAM plan - what is held twice, and how each copy goes

**COMPLETED for the first release - open items moved to [../REGULUS-NEXT-ROUND.md](../REGULUS-NEXT-ROUND.md) (2026-12-18).** Waves 0-5 are BUILT (TLK back in STN, NAV as SCR's library, FLT calling the derivation, H2). DROPPED: STN's `stn_stats` (not taken, SPEC 3.2 records why), the crossing counter (the crossings are counted from the call sites, SPEC 17.21.1), the old rule-2 comments (rewritten or gone). The soak union and the quoted figures are the release's final pass. Where this plan and [../../REGULUS-SPEC.md](../../REGULUS-SPEC.md) differ, the SPEC is right.

Started 2026-12-10 on `1bfcf11b4` (`RR_ABI` 143, the branch
`claude/space-combat-sim-plan-ghcnlx`). This is a plan: it records what
was measured, what each copy would cost to remove, and what the owner
decided (section 6, 2026-12-10). It is not the contract; `docs/REGULUS-SPEC.md` is, and every
wave below writes its SPEC section before its code.

It answers the owner, 2026-12-10: *"A previous session finished the
'everything' part. This should allow moving duplicated in-RAM data together
and letting both segments share it. The previous session said this was
worth about 10K RAM at no disk cost (the duplicated data on disk mostly
already gets compressed away). Make a plan for this."* **The premise's disk
half is wrong** (MEASURED, section 4): the duplicates were NOT free on the
disk - cutting every second copy packs THE IMAGE 3,018 bytes smaller.

**Revised 2026-12-10 for the owner's decisions** (section 6): rule 2 is
relaxed (a module may call a module resident whenever it runs), TLK goes
back into STN, NAV becomes SCR's library, FLT calls the derivation, H2 is
taken, and the ratchet is a host check inside an existing row.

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
window's close (7.6; 1.1 below), and slots V and W2 hold one VID and one R3D
build, so every pair below is co-resident on every machine.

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

### 1.1 Who is resident with whom (MEASURED, from the spine)

Rule 2 now turns on this (section 6, D1), so it is read off the code rather
than the prose: `apps/regulus/regulus.asm` at `1bfcf11b4`.

**RESIDENT TOGETHER, always: THE MODULE BLOCK** - FLT (W1), NAV (M2), SCR
(M3), SHL (M1), STN (M4), TLK (M5), STC (M6), SND (S). The door's
`rr_cfill` decodes THE IMAGE whole (7.6.2) and marks all eight resident
(`rr_sres`); `rr_mload` then INITs a module in place and reads nothing.
Nothing lays another module or any scratch into their slots: the composer's
home and THE RUN'S RAM are in THE ADAPTER'S BLOCK (2.4, 13.2.2), and a
delta's base uses the block's bottom only at a door that re-lays it whole
(7.6.3). The two ways out are whole-block: a RE-CUT or an EVICT's miss
re-lays all eight at a door, `rr_bindall` rewrites every context block
after it, and every module INITs again. (`RRMB_EVICT`, a test's hook, only
forgets the mark - `rr_cevid` - and moves no byte.)

**Resident, but NOT callable**: slot V's occupant (VID, VP or VIDC) and slot
W2's (one of four R3D builds) - resident always, but WHICH one is the
adapter's and a re-cut replaces it; DBG (X1, a debug package's, toggled by
Shift+F10); the cockpit composer (a kit member in a home lent as THE RUN'S
RAM, 13.2.2).

**LOADED (INITed and bound) is narrower than resident**, by mode row
(`rr_modetab`; a row only LOADS, `0` = as it is, and nothing unloads a
module of the block but a door's `rr_unload_all`, the mailbox and SHL's
`sh_rungo`):

| module | loaded |
|---|---|
| FLT, SHL, SND (and VID, R3D) | every mode (`RR_ALL`, `RR_ALLN`) |
| NAV | a SYSTEM's modes (`RR_ALLN`), the hold; **never in a Skirmish** (`RR_ALL`: "never NAV"); `sh_rungo` unloads it and SYSTEM loads it again between two frames |
| SCR | a SYSTEM's modes and the hold - **and in a Skirmish's scan** (`sh_key`'s X: `RRSV_MODREQ` RRM_SCR), where NAV is not loaded |
| STN, TLK, STC | from the first HOLD (`rr_mhold` names all three) until the door; never apart |

So the owner's "NAV and SCR are always loaded together" (D3) holds for
RESIDENCY and not for loading: SCR runs in a Skirmish with NAV resident but
not INITed. The rule as written into REGULUS-SPEC 3 (D1) therefore tests
residency, and adds the one condition loading needs: **a callee not loaded at
that moment is entered only at routines that read its image and the shared
segments and write nothing of its own.** Every call this plan adds meets
that: `rrnavm.inc`'s exports read NAV's tables (image data) with DS = STATE,
and `rd_derive` reads `rrdtab.inc`, the stock blocks and `rrw_rec` (image
data, checked in the listing: no bss) and writes STATE. Today's `RRC_STC`
is written from the slot's OCCUPANT (`rr_slnv`, 0:0 until the hold); a link
whose caller can run before the callee is loaded is written from RESIDENCE
(`rr_sres` and the slot's segments) instead - a change to `rr_bindall`,
Wave 2b's.

## 2. The mechanisms, priced

Four ways to hold a thing once, with what each costs on the 8088.

**(a) A shared DATA segment**, read with a segment override or by loading
ES. An override is one byte and, with its fetch, ~4-6 cycles a reference
on the 8088 (the fetch floor, PERFORMANCE.md Part 2); loading ES from the
context block (`mov es, [rr_ctx + RRC_x]`) is ~4 bytes and ~18 cycles, once
a routine. **Where a module already reads its tables through ES, moving
them costs nothing a reference**: NAV's tick and SCR run with DS = STATE and
ES = the module's own image (`rrnavm.inc`'s header), so `nv_cosq` and
`nv_ease` are read `[es:...]` today. The real costs of (a) are elsewhere: a
new carve row rounds to a KB, the member must come off the disk, and a
POINTER THAT ESCAPES (a table address handed to a caller that reads it
DS-relative) has to carry its segment - 19.13.3 refused moving the front's
tables into STC for exactly that. **A resident module's image is itself
such a segment** (1.1): reading another module's tables through its data
segment needs no new row - H2's cheap form.

**(b) A far call into a co-resident module** (rule 2 as of 2026-12-10, D1):
the code once, a jump table in the callee, a thunk in each caller, and a
LINK the spine writes into every context block at every rebind (rule 4).
The STC form - `call far [fp + 4n]` / `ret` in the caller, `call routine`
/ `retf` in the callee - is MEASURED in 19.13.3 at **~36 us a crossing** at
4.77 MHz. When the callee reads its OWN tables (STC reads its caller's; N1
and F1 do not), its row also sets its segment register from the caller's
link, read through the caller's segment at the fixed `rr_ctx` offset every
module shares:

```
    push ds                       ; (ES for NAV's routines)
    mov ds, [rr_ctx + RRC_Lx + 4] ; the callee's data segment, from the
    call routine                  ;   CALLER's context block
    pop ds
    retf
```

~10 bytes a row and ~45 cycles (~10 us) more a call (PREDICTED: push 14,
the load ~18 with its fetch, pop 12). Rule 5 prices it: a screen's path
(per row, per key) or a cold path, never a tick or a glyph loop. A link is
**6 bytes**: the jump table's offset, the callee's CODE segment and its DATA
segment (on kern_mega two selectors, rewritten with the rest).

**(c) Merging the two modules** - one header, one verb table, one copy of
everything they shared, and the calls between them near. Costs segment room
under the one real limit, 64KB (the owner: *"The only reason we split
anything, at all, is so it doesn't go over 64k"*).

**(d) Left twice**, because one of the above costs more than it saves or
puts a crossing in a hot loop.

## 3. Item by item

### S1. The station front: TLK's copy - **~7.1KB, ESTIMATED from MEASURED parts** - (c), TLK merged back into STN - **DECIDED (D2)**

TLK holds a full FRONT (4,179 bytes of tables: `rrstncd.inc` 967,
`rrstn.inc` 1,895, `rrarms.inc` 1,165, `rrdtab.inc` 152) and part A (2,255
zeros) because the core runs on its caller's DS and reads both at
`STC_F0`-relative offsets. TLK's own code names the front's tables twice and
part A 421 times (counted in the source); STN's own code 36 and 1,449.

- **(a) is refused**: part A is the callers' working state (1,870 references
  between them, plus 359 in the core), and 19.13.3 already measured that only
  26 bytes of the front's tables leave no pointer behind.
- **(c)**: one module, STN, with TLK's pages and talks as a screen of its
  own again. Gone: TLK's front and part A (6,434), its thunks (251) and far
  pointers (164 bss), its header and context block (80), its verb table, and
  the `rrmsnc.inc` routines STN and TLK both carry (285).
  **Merged need ~50,100 bytes** (39,565 + 17,692 less ~7,150).
- **The 64KB check** (the owner: the merge is fine *"if the upcoming
  additions (rng branches) will fit - which they better not take 15k"*):
  REGULUS-TALK-ROLLS-PLAN's GUESSES for everything it proposes in TLK and
  STN - the roll engine ~300 (4.5), the hurt event's TLK half 40 (5.1),
  hull/shield/lose/standing/delay 137 (6.1-6.5), tracker 70, jam 120 (with
  the derivation's 15), debt 105, stolen item 40, ammunition 20 (6.7-6.11);
  credits (`takecr`, 6.6) 0 - sum to **~830 bytes**. The merged module is
  then **~50.9KB, ~14.6KB under 64KB**; with S1b below **~57.4KB, ~8.1KB
  under** (~7.3KB if every guess doubles).
- No time changes: the messages between STN and TLK become near calls or
  disappear; the core's calls are S1b's.

### S1b. STC folded into the merged STN - **756 bytes, MEASURED parts** - (c) - **RECOMMENDED, the owner to confirm (Q2)**

With S1, STC's callers are one module. Rule 2 no longer needs STC to be a
module, so it can be STN's source again:

- **Saved, MEASURED from the listings**: STC's header, context block, verb
  table, 41-row jump table and bind (341 bytes of `<top>`), STN's 41
  thunks and `stc_bind` (`rrstcx.inc`, 251), STN's far pointers (`STC_FPAT`,
  164 bss): **756 bytes**, and slot M6's carve row (8KB today, 979 idle).
- **Retired with it**: rule 3's one exception (the core's `cs:` reads -
  `RD_CSEG`: in STN the tables are read through STN's own DS), THE FRONT as
  a layout three modules are held to (`rrstcf.inc` becomes plain STN source,
  `STC_LIB`'s NOBITS arm and `tools/rrstcchk.py` go), `RRM_STC`, slot M6.
- **Time** (PREDICTED): every core call becomes a near call - 232/281
  crossings at a STATION open, 250/301 at a HOLD open (19.13.3's counts),
  at ~25 us saved each (the far call and `retf` less a near `call`):
  **~6-8 ms off a station or hold open** on the 5150.
- **Against it**: ~6.5KB of the segment's room. The merged module lands at
  ~56.6KB, ~57.4KB with the talk rolls - ~8KB for every later station,
  mission, encounter and trade feature before something has to be split out
  again. If that day comes, the seam that is clean under the new rule is the
  old one (the pages and talks) - and a callee that sets its own DS (2(b))
  means the split would no longer need two FRONTs.
- **Recommendation**: fold, in Wave 2 after S1 measures, **if** S1's merged
  need comes in at or under ~51KB (the estimate); otherwise keep STC and
  report. The owner decides the trade (Q2): 756 bytes and ~7 ms a station
  open against ~6.5KB of STN's room.

### N1. NAV's arithmetic for SCR - **~2.2KB, ESTIMATED** - (b), NAV the callee, SCR the caller - **DECIDED (D3)**

SCR carries `rrnavm.inc` (1,086) for the map's range, jump time and risk
and a scan's range and danger, and with it the tables only those routines
read (`nv_cosq`, `nv_ease`, `nv_rbody`, `nv_kclass`, `nv_jamt`,
`nv_jstock`, `nv_nebt`: 1,338; SCR's own code names none of them), plus
`rrfuel.inc` (188) and `rrstnrec.inc` (106). 2,718 bytes.

- **No exception needed** (D1, 1.1): NAV is resident whenever SCR runs.
  NAV is NOT loaded in a Skirmish's scan, where SCR runs - so every export
  must read only NAV's image and STATE and write nothing of NAV's. The
  wave lists each routine's verdict; `nv_sdec` (writes the caller's DS:DI,
  no tables, ~25 bytes) stays duplicated, a crossing for it being a bad
  trade.
- **NAV keeps its copy, near, and NAV's tick does not change by an
  instruction** - which is the owner's bar for the tick (2.2). SCR's copy
  goes.
- **The contract** is `rrnavm.inc`'s own: DS = STATE, ES = the module whose
  tables are read. SCR runs DS = STATE, ES = SCR, so SCR's thunk is `call
  far [es:nvl_fp + 4n]` / `ret`, and NAV's row (2(b)) is `push es` / `mov
  es, [es:rr_ctx + RRC_LNAV + 4]` (read through SCR's ES: SCR's own context
  block) / `call` / `pop es` / `retf`. The link replaces the STATE word
  (`NV_SEGD`) the first version of this plan needed: rule 4 holds because
  the spine writes it.
- Cost: ~18 thunks in SCR (~110), their far pointers (~72 bss), NAV's rows
  (~200), the link (counted once, below). **Net ~2.2KB.** Time: ~36 us +
  ~10 us a call, only on SCR's screens (the map, the scan), never in a frame
  of flight. The wave counts the calls a map redraw and a scan make (an
  `RRDB_CROSS`-style counter in SCR's emulation) before calling it cheap.
- SCR's strings from `rrnav.inc` (271) stay: SCR reads them DS-relative at
  ten sites and they are not worth a segment.
- Extensions on the same table, each ESTIMATED and optional: SHL's `rg_name`
  (611; NAV loaded only in a SYSTEM, so the export must be image-only -
  `rg_name` reads its tables DS-relative, so its row swaps DS, the 2(b)
  form). STN's `rrmsnc.inc`/`rrhops.inc` against NAV's: ~400-700 after S1.

### F1. FLT's derived ship - **~1.25KB, ESTIMATED** - (b), FLT calls the derivation directly - **DECIDED (D4)**

FLT assembles `rrderive.inc` (1,069) and `rrdtab.inc` (190, read by nothing
else in FLT) for two cold paths: `fl_shipin` at a CONTINUE's setup (DS =
FLT, ES = STATE), and `fl_derive` when the link asks (`RRSL_PSTAT` 2, after
SCR's pick-up or a breach; it swaps to DS = FLT, ES = STATE). The merged STN
(S1b; or STC, without it) holds the same routines once.

- **The call**: FLT's `call rd_derive` becomes a thunk through a link,
  `RRC_LSTN`, into STN's export row, at the same two points - **no timing
  changes**: the derived block is written in the same tick and the same
  frame as today, and the black box replays unchanged.
- **The DS issue** (the reason the first version of this plan had the spine
  sequence it instead): the derivation reads its tables (`RD_STOCK`,
  `RD_WREC`, `RD_UPFIT`, the `rd_*` tables) DS-relative, and on a call from
  FLT, DS is FLT's. **Solved by the callee setting its own DS** (2(b)):
  STN's row reads STN's data segment from FLT's link through FLT's DS. With
  S1b the tables are STN's own; without it STC's row loads the merged STN's
  DS, where THE FRONT is.
- **Not loaded**: STN is loaded only from the first hold, and a CONTINUE
  from the title derives before any. `rd_derive` is image-only (1.1:
  listing-checked, no bss) and writes ES:DI in STATE, so the call is legal
  under D1 - provided the link is written from RESIDENCE, not from the
  occupant (`rr_bindall`, Wave 2b). The wave proves no byte `rd_derive`
  reads is written by STN's code (a listing check of the cone).
- Cost: FLT -1,259 (both includes; `rrarms.inc`'s `rrw_rec` stays, FLT's own
  enemies read it), + 2 thunks (~12), + STN's row (~10). **~-1,250 bytes in
  W1.** Time: ~36 + ~10 us a derive, at two cold points.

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

### H2. The class presets - **~1.4-1.8KB, ESTIMATED** - (a) - **TAKEN (D5), after S1 and F1, re-measured then**

After S1, S1b and F1 the copies left are `fs_pship0-7` + `fs_eship0-21`
(1,440) in FLT and SHL, `stn_stats` (the same 384 as `fs_pship0-7`) in STN,
and `rrw_rec` (228) in FLT and STN.

- **Read rarely - confirmed in the source**: FLT copies one preset block at
  a fight's setup (`rep movsb` from `fs_pship0`) and reads one per enemy
  spawn (`fs_eship0`, a few a fight, in the tick but once a spawn); SHL's
  `sh_sel` at the SETUP screen; STN's `stn_stats` once a derivation. An
  override or an ES load per such read is ~4-18 cycles - unmeasurable.
- **The cheap form first** (2(a), D1): FLT is resident AND loaded in every
  mode SHL runs (1.1), so SHL reads the presets out of FLT's image through
  FLT's data segment from a link - no new carve row, no new member: SHL
  -1,440 (H1 leaves SHL the presets alone). `sh_sel` hands SI to stat-bar
  code, which then reads `[es:si]`; the wave lists each site.
- STN's `stn_stats` -> FLT's `fs_pship0` (-384) puts an override into
  `rd_derive`'s `RD_STOCK` reads and FLT's DS-relative ones; and FLT is
  not always the caller's DS there - re-measure after F1 before counting it.
- A COMMON member (a carve row) only if the cheap form fails.

### Left twice (d)

`rrgeom.inc` (54 in NAV, SCR and every R3D: R3D's projection in its frame),
`rrintel.inc`'s `in_sent` (108), `rrsitet.inc`'s `si_iwords` (94), the
STN/TLK/SND/composer runs of under 200 bytes, SHL's `rd_reprieve` (72: a
far call for 72 bytes is a bad trade, rule 2 or not), `nv_sdec`, and SCR's
271 bytes of NAV's strings. Together under 1KB.

## 4. What it buys

| item | mechanism | bytes off the claim | slots it touches (carve today -> after) | status |
|---|---|---:|---|---|
| S1 TLK into STN | (c) | ~7,150 | M4 39 + M5 18 -> one ~50KB | ESTIMATED (parts MEASURED); DECIDED |
| S1b STC into STN | (c) | 756 | + M6 8 -> the merged STN ~56.6KB: M4 + M5 + M6 65 -> ~56 | MEASURED parts; RECOMMENDED (Q2) |
| N1 NAV for SCR | (b) | 2,328 (SCR image; NAV +107, bss +36) | M3 30 -> 28 | MEASURED, BUILT (`RR_ABI` 145) |
| F1 FLT calls the derivation | (b) | 1,479 (FLT image; STN +18, the spine +30) | W1 26 -> 24 | MEASURED, BUILT (`RR_ABI` 147) |
| the links (`RRC_SIZE` 52 -> 60) | | ~-70 | 8 bytes in each of ~9 resident context blocks | ESTIMATED |
| P1 the pod | (a) | 551 | MODELS (no row) | MEASURED |
| H1 SHL's dead tables | trim | 404 | M1 (no row; idle 21 -> 425) | MEASURED |
| **planned** | | **~12,240** | **carve ~-12 to -13KB: headroom 20 -> ~32KB** | |
| H2 presets | (a) | 1,374 (SHL need; others +2 each, the spine +16) | M1 45 -> 44 | MEASURED, BUILT (`RR_ABI` 147); STN's 384 not taken |
| N1's extensions | (b) | ~1,000-1,300 | | optional |

Without S1b the planned total is ~11,480 and the carve ~-12KB.

**Disk** (MEASURED as an experiment, not a build): the eight module images
concatenated in block order pack to 120,243 bytes with `os88lz` LZB; with
EVERY second copy of section 1 cut out (15,436 bytes) they pack to 117,225:
**-3,018 bytes**. So the duplicates were NOT free on the disk, as the
premise said - about a fifth of them survived packing (code that names an
address differs byte-wise). The plan's subset should save **~2-2.5KB of
`REGULUS.O88`** (ESTIMATED), plus ~270 packed bytes for the pod. Nothing
grows the disk but N1's and F1's rows and thunks (~350 bytes raw).

**Load time** (PREDICTED): THE IMAGE decodes at 50.6 cycles an output byte
(7.6.2); ~12KB fewer module bytes is ~610K cycles, **~130 ms off every
first door** at 4.77 MHz, and the read shrinks with the part.

**kern_mega**: no new segment. S1 and S1b are two modules fewer (two
selector pairs fewer). A link's two words are NAV's or STN's CODE and DATA
selectors, rewritten by `rr_bindall` at every rebind - a real-mode
bracket's included - and the rows read them through the caller's own
segment, so nothing is read through CS (and S1b retires the one `cs:` read
the core had). H2's cheap form reads FLT's image through FLT's data
selector from a link. `regulusmega` is each wave's kern_mega row, and all
of kern_mega's sections count (CLAUDE.md, "On kern_mega, RAM IS RAM":
nothing here moves bytes above 1MB and calls it a saving).

**`RR_ABI`**: every wave bumps it. S1: `RRM_TLK` retired (its id unused, as
`RRM_REC` was), slot M5 retired; S1b: `RRM_STC` and slot M6 retired -
`RR_NSLOT` 11 -> 9, and as M5 and M6 are the last two numbers no other slot
moves; the mode rows (`rr_mhold` names STN alone), the debug block's
`RRDB_SLOTID` array two slots shorter. The context block: `RRC_STC` (dd)
becomes the link `RRC_LSTN` (6 bytes) and `RRC_LNAV` (6) follows -
`RRC_SIZE` 52 -> 60. N1: NAV's jump table as a verb's word (STC's verb 4 is
the model). F1: STN's export row. P1: the PROPS directory's row 29 empty.

## 5. The waves

Ordered by bytes per unit of risk. Each wave writes its REGULUS-SPEC section
first (rule: SPEC before code), verifies on the HOST (`make` and `make
regulus` into a private tree, `rrbudget`'s table, `kernsize` untouched),
and NAMES its rows; the rows run once, as one deduplicated soak union, after
the last wave (CLAUDE.md, Testing), then `test-full` once if the work
reaches the integration branch as major work.

### Wave 0 - the instrument (no RAM)

- [x] REGULUS-SPEC 3, rule 2 amended to the owner's rule (D1), and the four
      sentences that restated the old one (19.13.2, 19.13.3, 19.18.13's
      "Why not SHL's code", 21.15.5) - done with this revision.
- [x] `tools/rrdups.py`: the listing attribution of section 1, over a
      build tree; prints this plan's table. BUILT (listing half only; the
      identical-run search, the lower bound, is NOT built). On this tree's
      base (`8d38fe44a`) it reads **15,677 bytes** in 19 includes - section
      1's 15,436 plus `rrstcx.inc`'s 251 thunks (counted here: they are
      held twice), with `rrmsnc.inc` 1,275 and `rrhops.inc` 146 by label
      rather than 1,295 and 136. Every module's charged total equals its
      image (the tool refuses otherwise).
- [x] **The held-twice ratchet folded into `t_regulus_budget`** (D6; no new
      row - it is a host check, and that row already reads the listings): an
      allowance per include of the bytes held twice by co-resident modules,
      turning one way. It catches the regression that is both likely and
      silent: an include newly assembled into a second co-resident module
      (`rrnavm.inc` back into SCR for one new routine, `rrderive.inc` back
      into FLT) builds, passes every behaviour row, and spends RAM only a
      KB rung would ever show - which is how 15KB accrued. Red arm: SCR with
      `rrnavm.inc` again after N1 must fail it. Re-measure the row's `secs`.
      BUILT (REGULUS-SPEC 3.1): `HELD2`, exact per include; red arms SND
      with `rrgeom.inc` and (Wave 3) SCR with `rrnavm.inc` as source - both
      seen red. `secs` 3.5 -> 74 (measured 59 s off a built tree; the
      ratchet is ~1 s of it, the 3.5 was stale).
- [ ] The source comments that restate the old rule 2, rewritten when their
      files are touched: `rrstc.asm` 10, `rrtlk.asm` 12 (both gone, Wave
      2), `rrintel.inc` 5, `rrmsnc.inc` 7, `rrstnc.inc` 8 (rewritten in
      Wave 2), `rrnavm.inc` 5-6.
- Verify: `rrdups.py`'s table equals section 1 on this tree; the red arm
  goes red.

### Wave 1 - the free ones (~955 bytes, MEASURED)

- [x] H1: `rrsim.py emit`'s `FSIM_PRESETS` fence; SHL defines it. Prove by a
      symbol check that SHL's image names no fenced label. BUILT and
      MEASURED: SHL 33,144 -> 32,740 image (**-404**; M1 idle 21 -> 425, no
      carve row moves); the assembly is the symbol check (a fenced label
      named would not assemble; `sh_sel` reads by label, no arithmetic past
      the presets). Red arm in `t_regulus_budget`: the fence out, the
      held-twice ratchet refuses `rrsim.inc` 1,844 > 1,440.
- [x] P1: prop 29 an empty directory row; `rrprops.py` refuses a record
      naming it; `rrexact.py` skips it. BUILT and MEASURED: the PROPS
      21,991 -> 21,432 (**-559**; MODELS keeps 41KB - `RRP_ROOM` cannot drop
      a KB, 56 bytes short - so no row moves); the everything part 175,190
      -> 174,670 packed, `REGULUS.O88` 257,370 -> 256,842 (both with H1).
      The refusal is `rrmodel.refuse_empty`, called by `rrgal.py --emit`
      and `rrsite.py --emit` (`rrprops.py` is a viewer, no system record
      passes it); `rrrender.model_name(29)` is None, as R3D culls it. Red
      arms in `t_regulus_model`: the part with the pod's blob back, a rule
      set naming 29.
- Wave 1 MEASURED together: **963 bytes** (404 + 559); the launch claim
  unchanged, **434KB of 454, 20KB headroom** - both savings are idle room
  inside a KB (M1 425 idle, MODELS' PROPS room 968).
- Rows: `t_regulus_budget` (M1's ratchet text), `t_regulus_model`,
  `regulusprops`, `regulusexact`, `regulus-newrun`, `regulus-title`,
  `regulus-pod`, `regulusmods`.

### Wave 2 - S1, then S1b (~7.1KB + 756)

- [x] SPEC: 19.13.2 and 19.13.3 marked superseded (HISTORY), the merged
      module's section 19.13.4, 2's slot table, 3's rules 2, 3 and 5, 3.1,
      5.1, 7, 9 (`RR_ABI` 146: N1 took 145).
- [x] 2a: TLK's sources back into `rrstn.asm` as THE PAGES' STAGE of its
      FRAME (the screens' stage, then the pages', in one frame as the mode
      row ran them); the link's `RRSL_PG..PGB` became STN's bss
      (`st_pgrq`, `st_pgb`, `st_tpg`, `st_nsk`), the hand-back still a
      frame later. Slot M5 retired, the mode rows, the debug block, DBG's
      slot row, `rrbudget`'s `CARVE`/`MBLOCK`. MEASURED: STN 42,076 + 8,170
      = **50,246** (under ~51KB, so 2b).
- [x] Measure the merged need. At or under ~51KB: 2b. Over: stop, report,
      keep STC.
- [x] 2b: `rrstnc.inc` and `rrderive.inc` assembled into STN as plain
      source; THE FRONT's tables plain STN data; `RD_CSEG` and every `cs:`
      gone; `rrstcf.inc`, `rrstcx.inc`, `rrstcj.inc`, `rrstc.asm`,
      `tools/rrstcchk.py` and its Makefile rule retired; slot M6 retired;
      one bss chain off the image's end. MEASURED (merged over N1, RR_ABI
      146): STN **46,470 + 10,261 = 56,731** (was 64,914 in the three,
      **-8,183**), 8,805 under 64KB (~7,975 after the talk rolls' ~830); the
      launch claim 414 -> 405KB, headroom 22 -> 31KB; held twice 12,828 ->
      5,858. **`RRC_STC` was dropped, not renamed**: F1 (Wave 4) adds
      `RRC_LSTN` with the routines it exports, so the context block carries
      no link nobody calls (54 bytes now, `RRC_LNAV` at 48).
- Verify: `rrbudget` shows the merged M4 and its distance from 64KB; claim
  and headroom quoted from the build; 19.13.3's crossing count goes to 0.
- Rows: `t_regulus_stn`, `t_regulus_talk`, `t_regulus_budget` (M4/M5/M6 ->
  M4; its red arm "TLK assembled with the core's source again" becomes the
  ratchet's), `t_regulus_delta`, `t_regulus_intel`, `t_regulus_msn`,
  `regulus-hold`, `regulus-hold-exact`, `regulus-arrival`, `regulus-talk`,
  `regulus-feast`, `regulus-dock`, `regulus-dockface`, `regulus-forms`,
  `regulus-intel`, `regulus-intel-sites`, `regulus-mission`,
  `regulus-mission-log`, `regulus-topic`, `regulus-gatehail`,
  `regulus-hail-arrival`, `regulus-intercept-hail`, `regulus-event`,
  `regulus-slots`, `regulusmods`, `regulusmods-debug`, `regulusflight`
  (the debug block), `regulusmega`.

### Wave 3 - N1 (~2.2KB)

- [x] SPEC: 17.21's "shared source, never a call" becomes NAV's exports;
      `RRC_LNAV`, the jump table, the row form; each `rrnavm.inc` routine's
      verdict (exported / stays twice, and why) and its image-only proof
      (SCR's Skirmish scan runs with NAV not loaded). **BUILT** (17.21.1,
      5.1, 3.1; `RR_ABI` 145).
- [x] NAV's jump table and rows; SCR's thunks and `nvl_bind` at its FRAME's
      top (STC's `stc_bind` is the model); `rr_bindall` writes `RRC_LNAV`
      from residence. **BUILT**: `apps/regulus/rrnavx.inc` (`nvx_bind`,
      also at SCR's host door); nine exports, 11-byte rows. MEASURED
      (`make regulus`): SCR 28,194 -> 25,866 image (**-2,328**), bss +36,
      M3 30 -> 28 KB; NAV +107; every module +6 (`RRC_LNAV`); the launch
      claim 434 -> 432 KB, headroom 20 -> 22 KB; held twice -2,445.
      Host emulations of SCR lay NAV beside it (`tools/rrnavx.py`).
      Rows NOT yet run (the final pass).
- [ ] A crossing counter in SCR's emulation: calls a map redraw and a scan
      make, priced at ~46 us each, written into the SPEC. **NOT BUILT**: the
      crossings are counted from the call sites in 17.21.1 (one a map row,
      `1 + 2k` for the range/risk line, one a scan's danger line); no
      emulation counts them, and `t_regulus_galmap`'s galaxy map makes none.
- Verify: NAV's image byte-identical in its tick routines (a listing diff of
  `nv_tick`'s cone), SCR -~2.7KB, M3's carve from the build.
- Rows: `t_regulus_nav`, `t_regulus_navmod`, `t_regulus_galmap`,
  `t_regulus_salv`, `regulusnav`, `regulusnavkeys` (the Skirmish scan, NAV
  not loaded), `regulus-system`, `regulus-route`, `regulus-gal-map`,
  `regulus-gal-mapx`, `regulus-lane`, `regulus-salvage`, `regulus-pod`,
  `regulus-fuel`, `regulus-fuel-events`, `regulusframe` (must not move: the
  tick is untouched), `regulusmods`, `regulusmega`.

### Wave 4 - F1 (~1.25KB)

- [x] SPEC: 12.7.13's "one source, assembled into both" becomes "STN's,
      far-called by FLT at the same two points"; STN's export row; the
      image-only proof. **BUILT** (12.7.13.1, 2, 3, 3.1, 5.1, 19.13.4;
      `RR_ABI` 147).
- [x] FLT loses `rrderive.inc` and `rrdtab.inc`; `fl_shipin` and
      `fl_derive` call the thunk; STN's row sets DS from FLT's `RRC_LSTN`.
      **BUILT**: no thunk - one export, so FLT calls `call far [rr_ctx +
      RRC_LSTN]`, the link's first two words being the far pointer to row
      0; STN's verb 6 `stx_jt`, a 10-byte row; `rr_bindall`'s `rr_blink`
      writes both links from residence. **And `rrw_rec` left FLT too**
      (`RRARMS_NOREC`): the plan said FLT's enemies read it, but they read
      `rr_etier`'s own records - only the derivation read it (-228 more).
      MEASURED (`make regulus`): FLT 25,182 -> **23,703** image
      (**-1,479**), W1 26 -> **24 KB**; STN +18; every other module +6
      (`RRC_LSTN`); the spine +24 image, +6 bss; **the launch claim 405 ->
      403 KB, headroom 31 -> 33 KB**; held twice 5,858 -> **4,371**
      (-1,487); `REGULUS.O88` 256,580 -> 255,620 (-960).
- [x] The image-only proof: `t_regulus_save` lays STN beside FLT with
      its bss NOT zeroed and fails on any write into STN's segment or read
      of its bss, on every case (360) - red arms: the derivation writing
      STN's first bss byte, `RRC_LSTN` naming FLT's segment for STN's data,
      STN's `rd_wup`/`rd_ld` made a `ret`; the ratchet's red arm FLT with
      the three includes as source again (all three refused). Seen red on
      the host, the rows NOT run (the final pass).
- Verify: `t_regulus_save` against `rrship.derive_ship` through the call,
  from a CONTINUE with STN never loaded; a black-box replay byte-identical
  before and after.
- Rows: `t_regulus_save`, `t_regulus_ship`, `t_regulus_salv`,
  `t_regulus_stn`, `regulus-save-exact`, `regulus-run-save`,
  `regulus-salvage`, `regulus-pod`, `regulus-dock`, `regulusflight`,
  `regulusexact`, `regulusmega`.

### Wave 5 - H2 (~1.4-1.8KB), re-measured first

- [x] Re-measure with `rrdups.py` after Wave 4; the cheap form (SHL reads
      FLT's presets through a link) if the sites allow it, STN's
      `stn_stats` only if the re-measure says so. **Re-measured** (F1's
      tree): `rrsim.inc` 1,440 held twice (FLT, SHL: `fs_pship0-7` 384 +
      `fs_eship0-21` 1,056), `stn_stats` 384 (the same bytes as
      `fs_pship0-7`, in `rrstn.inc`, so not in `rrdups`' table), and
      `rrw_rec` 0 (F1 took FLT's). **SHL's sites**: `sh_sel` alone, read
      by the model byte and the five stat bars (`sh_svals`) - so `sh_sel`
      copies the preset into a 48-byte bss buffer and no reader changes.
      **BUILT, the cheap form** (REGULUS-SPEC 3.2, `RR_ABI` 147): a dw
      link `RRC_LFLT` (FLT's data segment, from residence) and
      `RRFLT_PRESETS` (FLT's `dw fs_pship0, fs_eship0` right after its
      context block - SHL, assembled apart, cannot know FLT's offsets);
      `rrsim.py emit`'s second fence `FSIM_NOPRESETS`. No carve row, no
      member, so no carve rounding to pay. MEASURED (`make regulus`): SHL
      32,748 + 12,915 -> **31,326 + 12,963** (**-1,374** need: -1,422
      image, +48 bss), M1 **45 -> 44 KB**; FLT +6, every other module +2,
      the spine +14/+2; **the launch claim 403 -> 402 KB, headroom 33 ->
      34 KB**; held twice 4,371 -> **2,931**; `REGULUS.O88` 255,620 ->
      255,220. Red arms: `t_regulus_save`'s `sh_sel` check with
      `RRC_LFLT` 48 bytes off; the ratchet with SHL's presets back - both
      seen red on the host.
- [ ] **STN's `stn_stats` NOT taken** (recorded in REGULUS-SPEC 3.2): ~376
      bytes net (an override of DS round `rd_derive`'s one `rep movsw`,
      ~8), no rung, but every host emulation of STN's derivation
      (`t_regulus_stn`, `_intel`, `_msnmod`, and `_save`'s FLT case) would
      have to lay FLT beside STN, and `rd_derive` - entered from FLT
      through F1's row - would read a third module's image. The owner's
      call: it is worth taking the next time STN's 64KB room is short.
- Rows: `t_regulus_budget`, `regulus-newrun`, `regulus-title`,
  `regulus-gen-setup` (SETUP's rows, `sh_sel`), `regulusflight`,
  `t_regulus_save`, `regulusmega`.

### After the last wave

- [ ] One soak union of the rows named above, then `test-full` once.
- [ ] `rrbudget`'s claim and headroom, `REGULUS.O88`'s size and clusters,
      and the ratchet's total quoted from the build into this plan and
      REGULUS-SPEC 2.

## 6. Decided (the owner, 2026-12-10)

- **D1 - rule 2 relaxed.** *"Modules can call each other, yes? That should
  not be a rule. The only ones that can't are the ones that are not always
  loaded at the same time. System modules are a completely different
  thing."* REGULUS-SPEC 3 rule 2 now says so, with residency as the test
  (1.1) and STC as its worked example.
- **D2 (was O1) - TLK back into STN: yes.** *"The only reason we split
  anything, at all, is so it doesn't go over 64k. So if the upcoming
  additions (rng branches) will fit - which they better not take 15k - then
  putting them together is fine."* They fit: ~830 bytes (S1).
- **D3 (was O2) - N1: yes**, no exception: NAV is resident whenever SCR runs
  (1.1; loaded is narrower, and N1's exports are image-only for that).
- **D4 (was O3) - F1 re-planned**: FLT calls the derivation directly, same
  timing; the callee sets its own DS.
- **D5 (was O4) - H2: yes**, if it saves RAM without much performance cost -
  it does (the presets are read at a setup, a spawn and a derivation).
  After S1 and F1, re-measured.
- **D6 (was O5) - the ratchet**: *"If there is value in the soak - as in, it
  will catch something we are likely to break without immediately noticing.
  Else no, we tend to make too many soaks."* No new row: folded into
  `t_regulus_budget` (Wave 0), because what it catches is likely and silent.
- **D7 - the disk premise corrected**: the duplicates cost 3,018 packed
  bytes; kept in section 4.

## 7. Decided (the owner, 2026-12-10, second round)

- **Q1 - "loaded" read as RESIDENT: confirmed** (*"As long as it technically
  works this sounds fine"*). N1 and F1 go ahead on it.
- **Q2 - fold STC into STN (S1b): yes** (*"we are close to feature complete
  so this is fine"*).
