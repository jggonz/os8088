# REGULUS-SPEC - Regulus Run's binding contract

**Status: Wave 0 (the walking skeleton).** This is the contract between the
spine and its modules. `apps/regulus/rrabi.inc` is the same contract as
constants and macros; the two change together, and `RR_ABI` is bumped when
they do. Until the game merges nothing old is kept: a bump means "rebuild
everything" (docs/plans/REGULUS-PLAN.md 10.1).

The plans say why: [REGULUS-PLAN.md](plans/REGULUS-PLAN.md) (the whole game,
section 4 for this architecture) and
[REGULUS-COMBAT-PLAN.md](plans/REGULUS-COMBAT-PLAN.md) (Phase 1). This file
says only what is pinned. Cited as `REGULUS-SPEC N`. SPEC.md has no section
for the game yet.

What is NOT pinned yet, and is reserved for the agents that own it: the
interiors of TABLES and MODELS (SCENE is section 11, STATE and the input word
section 12) and Regulus-16's values. The recording's file is tools/rrsim.py's .RRC (section 15.4).

---

## 1. The pieces

| piece | file | what it is |
|---|---|---|
| the SPINE | `apps/regulus/regulus.asm` | segment 0 of `REGULUS.O88`: the identity, the launch claim, the module manager, the services, the one fullscreen bracket and its frame loop, the debug block. The only code that calls the kernel |
| a MODULE | `apps/regulus/rr*.asm` | one separately assembled part: code and the private data its loops run over, with a header and a verb table. Loaded into a SLOT |
| a SHARED SEGMENT | - | data only: STATE, SCENE, COMPOSE, TABLES, MODELS |
| the contract | `apps/regulus/rrabi.inc` | assembled into the spine and every module |
| the loader | `apps/os88pinto.inc` | `op_into`: one lazy part read and expanded into a segment the caller names (an SDK include, new with this game) |
| the budget gate | `tools/rrbudget.py` | run by `make regulus` before the package is stitched |
| the host probe | `tools/rrprobe.py` | reads the debug block and drives its mailbox on MartyPC |
| the bad-scene benchmark | `tools/rrbench.py` | 6.5's measurement: snapshots a build, runs the host-stepped fight on MartyPC's three machines, reports per stage |
| the exactness harness | `tools/rrexact.py` | 11.3's check: pins packets through SCENE and diffs what R3D drew against `rrrender` |
| the cockpit's art | `tools/rrpanel.py` | the cockpit's art SOURCE and its converter to per-adapter assets (section 13) |
| the portraits and comms | `tools/rrface.py` | the pilots' art (`apps/regulus/art/pilots/*.face`) and the comms (`apps/regulus/art/comms.txt`) into `REGULUS.ART`, the game's data file beside the package (13.5) |

The modules so far: `rrvid.asm` (VID, slot V: two builds of the one source,
VIDH for Hercules - a lone Hercules's two pages, section 8.4 - and VIDC for
the CGA, section 13), `rrvp.asm`
(VP, slot V on a VGA or an EGA: section 8.3), `rr3d.asm` (R3D, slot W2:
section 11; four builds of the one source, R3D, R3DC, R3DP and R3DH, one a
format or a target - section 11.5), `rrflt.asm` (FLT, slot W1: section 12), `rrsnd.asm` (SND, slot
S: section 14), `rrshl.asm` (SHL, slot M1: section 15) and `rrdbg.asm` (DBG,
slot X1: section 16), which is loaded only when it is asked for.

## 2. Memory: slots and budgets

Everything is granted **once, at launch**, as the parts standard's carve
(SPEC.md 20.12): seven slots and five shared segments, every one an
`OP_ZERO` row of the spine's part table, so launch reads no part and a
refusal costs no disk and is said in a toast. After launch the game asks the
kernel for no memory. Rows, in order:

| row | what | KB | constant |
|---|---|---|---|
| 0 | slot **V** - `VID` | 16 | `RRS_V` |
| 1 | slot **W1** - world simulation (`FLT`) | 28 | `RRS_W1` |
| 2 | slot **W2** - world renderer (`R3D`) | 32 | `RRS_W2` |
| 3 | slot **M1** - mode module (`SHL`, later `NAV`, `GAL`, ...) | 24 | `RRS_M1` |
| 4 | slot **S** - `SND` | 12 | `RRS_S` |
| 5 | slot **X1** - `DBG` | 16 | `RRS_X1` |
| 6 | slot **X2** - `REC` | 8 | `RRS_X2` |
| 7 | STATE | 8 | `RRSEG_STATE` |
| 8 | SCENE | 2 | `RRSEG_SCENE` |
| 9 | COMPOSE | 16 | `RRSEG_COMPOSE` |
| 10 | TABLES | 8 | `RRSEG_TABLES` |
| 11 | MODELS | 16 | `RRSEG_MODELS` |
| 12 | the MODULE CACHE (section 7.4) | 56 | `RR_CACHE_KB` |
| 13..23 | the modules, `OP_SEG, OP_LAZY \| OP_COMP \| OP_SELF`: VID, R3D, DBG, FLT, SND, SHL, VP, R3DC, R3DP, R3DH, VIDC | - | - |

The launch claim is **242KB** plus the spine: 186KB of slots and shared
segments and the 56KB module cache. The ceiling for the whole game is 448KB
(a budget).

**A slot's size is its occupant's budget**, and a slot holds one module at a
time. `tools/rrbudget.py` prints the table on every `make regulus` and fails
the build when:

- a module's image + bss passes **90%** of its slot (it warns from 75%);
- a module's IMAGE exceeds its slot less `RR_LOAD_ROOM` (1,536 bytes): the
  slot is the loader's read buffer (section 7.2);
- the spine's image + bss passes `RR_SPINE_MAX`, **12KB** (also an `%error`
  in `regulus.asm`);
- a module's `abi` differs from `RR_ABI`, or its header is malformed;
- a module's listing shows a direct far call, which is a kernel cell;
- the modules one machine caches (section 7.4: every module, but of the
  alternates - slot V's three, slot W2's four - only the pair a machine
  loads, `rrbudget.py`'s `MACHINES`) pass the cache's `RR_CACHE_KB`, or that
  is over 64.

A module that passes 75% is split by the overall plan's 4.7 playbook. The
spine holds nothing game-specific: a routine that knows what a ship is does
not go there.

## 3. The five rules a module lives by

1. **No `OSAPI_*`.** Every kernel call is the spine's. A module asks the
   spine (section 5). `os88api.inc` may be included for constants.
2. **No module-to-module call.** The spine sequences modules; they meet only
   in the shared segments. Any module can therefore be absent or replaced.
3. **Nothing through CS.** No `cs:` override, read or write, anywhere. Under
   kern_mega's protected mode a module's code and data are two selectors.
4. **No banked segment.** A segment is read from the context block at the
   moment of use (`mov es, [rr_ctx + RRC_COMPOSE]`). The spine rewrites
   every loaded module's block whenever a segment could have changed, and a
   real-mode bracket on kern_mega changes all of them (section 6).
5. **No boundary in a loop.** A far call across a boundary is ~280 cycles
   (derived in docs/plans/completed/WIREARENA-PARTS-PLAN.md). The budget is
   16 crossings a frame; `RRDB_CROSS` counts them.

## 4. A module

### 4.1 The header (`RRH_*`), at offset 0 of the module's segment

```
+0   db 'RRM1'      magic
+4   db id          RRM_*
+5   db abi         RR_ABI
+6   db slot        RRS_*: the slot it must be loaded into
+7   db nverbs
+8   dw image       bytes of image: exactly the part's length
+10  dw bss         bytes the loader zeroes after the image
+12  dw ds_cell     WRITTEN BY THE SPINE: the module's own data segment
+14  dw ctx         offset of the context block
+16  dw verb...     near offsets, nverbs of them
```

A module is assembled with `org 0` and no relocation. Its source:

```nasm
    cpu 8086                        ; in the file itself: t_asmrules reads it
%include "rrabi.inc"
    RR_MODULE RRM_VID, RRS_V        ; id, slot
        RR_VERB vid_init            ; 0 INIT
        RR_VERB vid_exit            ; 1 EXIT
        RR_VERB vid_info            ; 2 INFO
        RR_VERB vid_selftest        ; 3 SELFTEST
        RR_VERB vid_present         ; 4.. the slot class's verbs
    RR_VERBS_END                    ; emits rr_ctx, the context block
    ...code and data...
my_var  equ rr_image_end + 0        ; bss: an equ chain off rr_image_end
    RR_MODULE_END 2                 ; bytes of bss
```

### 4.2 Verbs

Verbs 0-3 are every module's: `RRV_INIT` (after every load; CF=1 refuses and
the slot is emptied), `RRV_EXIT` (before the slot is reused and when the
bracket ends), `RRV_INFO` (AX = the module's version word), `RRV_SELFTEST`
(CF=0 passed).

Verbs from `RRV_FIRST` (4) belong to the **slot class**, not to a module:
whichever module occupies the slot answers them.

| slot | verb | in | out |
|---|---|---|---|
| V | `RRV_V_PRESENT` 4 | - | COMPOSE's dirty list copied to the card |
| V | `RRV_V_HUD` 5 | - | at most one instrument redrawn (section 13.3) |
| V | `RRV_V_PICK` 6 | AX = FSX caps mask, DX = `VID_*` kind, CX = attempt | AL = an `FSXM_*` to try; CF=1 no more |
| V | `RRV_V_SETUP` 7 | DX:SI -> the kernel's `FSI_*` block | `RRC_GEOM` of its own context filled; CF=1 cannot |
| V | `RRV_V_OPTS` 8 | - | the options record changed: apply it (5.4; `RRO_NOFACE`, 13.5) |
| W1 | `RRV_W1_TICK` 4 | AX = the input word | one simulation tick |
| W1 | `RRV_W1_FRAME` 5 | - | the SCENE packet written |
| W2 | `RRV_W2_DRAW` 4 | - | COMPOSE and its dirty list written |
| M1 | `RRV_M_TICK` 4, `RRV_M_FRAME` 5 | as W1's | a menu or map |
| S | `RRV_S_SERVICE` 4 | AX = rate periods since its last call, every one (1 .. any) | AX = periods it may sleep through (section 14.2) |
| S | `RRV_S_HUSH` 5 | - | every voice keyed off now: a gap the spine cannot service through follows (section 14.2) |
| W1 | `RRV_W1_OPTS` 6 | - | the options record changed: apply it (5.4) |
| S | `RRV_S_OPTS` 6 | - | the same, SND's |
| X1, X2 | `RRV_X1_TAP`, `RRV_X2_TAP` 4 | AL = an `RRT_*`, AH = the stage (section 9) | - |

Every verb the frame loop calls also receives **DX = the tick counter (low
word) and CX = the frame counter (low word)**.

### 4.3 The register contract of a verb (binding)

On entry, by FAR call from the spine:

- **DS = the module's own data segment** (its image at DS:0, its bss after).
- **CS = the module's code segment.** In real mode it equals DS. Under
  kern_mega's protected mode it is a different selector with the same base.
- **SS:SP = the UI task's stack, and SS is not DS.** `[bp+n]` addresses the
  stack; a stack address is never dereferenced through DS. Keep frames
  small: the stack is the kernel's task stack with the bracket on it.
- **ES is undefined.** Load it from the context block.
- AX, CX, DX, SI and DI are the verb's arguments. **BX and BP are not
  passed** and are undefined.
- DF = 0, interrupts on.

On exit: `RETF`, with SS:SP as entered and DF = 0. AX and the flags are the
verb's answer. Every other register, ES included, is the module's to
clobber; the spine restores its own DS.

A verb never calls a verb, and never changes the mode or loads a module
itself: it queues a request (`RRSV_MODREQ`, `RRSV_MODEREQ`) that the spine
carries out between frames.

### 4.4 Calling a module: `rr_mcall` (spine only)

`BL` = a slot, `BH` = a verb; AX, CX, DX, SI, DI pass through. Out: the
verb's AX and flags; BX, CX, DX, SI, DI, BP and ES are clobbered; DS is the
spine's again. **CF=1 with AX = `RRE_NOVERB`** when the slot is empty or has
no such verb, so a stage whose module is absent costs a compare.

It is addressed by SLOT, not by module id (a deviation from the plan's
wording): the loop's stages are slot-class verbs, and a module id is only
what the loader is asked for.

The transfer is built as push/push/`RETF`, Wire Arena's `wa_rcall`: the
verb's offset is read through the module's own DS, the code segment through
the spine's DS, and nothing through CS.

## 5. The context block and the services

### 5.1 The context block (`RRC_*`, `RRC_SIZE` bytes at `rr_ctx`)

Zeros in the module's image; filled by the spine after a load, after the
mode set, and first thing inside the bracket.

| offset | field |
|---|---|
| `RRC_STATE` 0, `RRC_SCENE` 2, `RRC_COMPOSE` 4, `RRC_TABLES` 6, `RRC_MODELS` 8 | dw: the shared segments |
| `RRC_SVC` 10 | dd: the spine's service entry (offset, segment) |
| `RRC_SDS` 14 | dw: the spine's data segment |
| `RRC_GEOM` 16 | `RRG_SIZE` (32) bytes: the adapter geometry record |

`RRC_SDS` is also how DBG reaches the debug block: `RR_DBG_OFF` in that
segment.

### 5.2 Services

```nasm
    RR_SVC RRSV_TONE        ; mov ah, n / push [rr_ctx+RRC_SDS] / call far [rr_ctx+RRC_SVC]
```

DS must be the module's own at the call. AH is the service number, so a
byte argument rides in AL. **A service keeps every register but AX and the
flags.** A service never calls a module - but slot S, which is a LEAF: the
sound poll (`RRSV_SNDPOLL`) runs its `SERVICE`, and the two disk services
run its `HUSH` before they reach the kernel (section 14.2). SND itself
calls neither, so the nesting is one deep.

| n | service | in | out |
|---|---|---|---|
| 0 | `RRSV_FREAD` | DS:SI = a NUL 8.3 name, ES:DI = a buffer, CX = its bytes | CF=0 AX = bytes read (the whole file); CF=1 AX = `FERR_*` |
| 1 | `RRSV_FWRITE` | DS:SI = a name, ES:DI = bytes, CX = count | creates or replaces; CF=1 AX = `FERR_*` |
| 2 | `RRSV_MODREQ` | AL = a module id, or `RRQ_UNLOAD` \| a slot | queued for the frame's end; CF=1 queue full |
| 3 | `RRSV_MODEREQ` | AL = a mode row | queued likewise |
| 4 | `RRSV_TONE` | BX = Hz (0 off), CX = ticks | CF=1 refused |
| 5 | `RRSV_RAND` | - | AX = a COSMETIC random word (the spine's own generator; never feeds STATE) |
| 6 | `RRSV_TRACE` | BX = a word | left in `RRDB_TRACE` |
| 7 | `RRSV_PANIC` | AL = an error | recorded in `RRDB_ERR`; the game leaves the bracket |
| 8 | `RRSV_QUIT` | - | the game leaves the bracket after this frame |
| 9 | `RRSV_GLYPHS` | ES:DI = `RR_GLYPH_BYTES` (512) | the kernel's 8x8 glyphs for 32..95 (`OSAPI_FONT_GLYPHS`), copied; CF=1 none. Asked at INIT, before a foreign mode |
| 10 | `RRSV_SNDINFO` | - | AL = `RRSNI_*`, AH = the chip (section 14.1). No kernel call |
| 11 | `RRSV_FMCLAIM` | - | the FM chip's channels 0..7 (OPL2 mode); CF=1 refused |
| 12 | `RRSV_FMREL` | - | every channel off, the chip given back |
| 13 | `RRSV_OPLW` | DS:SI = CX `{register, value}` pairs | ONE `SNDV_OPLW`; AX = pairs written, CF=1 AX = `SNDE_*` |
| 14 | `RRSV_SNDWAKE` | BL = an `RRSEG_*` (0FFh none), DI = an offset | slot S's wake word (section 14.2) |
| 15 | `RRSV_KEY` | - | AX = the oldest key queued for the mode module (int 16h's AX), 0 none (section 15.1) |
| 16 | `RRSV_SETINP` | BX = an input word | every later TICK stage of this tick receives it (the demo, 15.3) |
| 17 | `RRSV_INFO` | - | AX = the offset of the spine's INFO record (`RRI_*`, below) in its data segment (`RRC_SDS`). No kernel call |
| 18 | `RRSV_PAGE` | AL = a display page, `\| RRP_NOW` (80h) for no wait | `OSAPI_FSX_PAGE`: that page on the glass once the retrace has latched it (SPEC.md 53.10); with `RRP_NOW` (`FSXP_NOW`, SPEC.md 53.10.1) selected and returned at once - a Hercules shows it then, a CRTC at the next retrace, which `RRSV_LATCH` waits for. CF=1 refused (sections 8.3, 8.4) |
| 19 | `RRSV_SEGAT` | BX = a segment (the card's), CX = paragraphs | AX = a segment based there: the sum on a real-mode kernel and in a real-mode bracket, `OSAPI_SEG` `SEG_AT` re-aiming the spine's ONE window under kern_mega's protected mode, where a sum names another descriptor (rule 4) - so one such segment is live at a time; CF=1 none. VP's page 1 (8.3) |
| 20 | `RRSV_SNDPOLL` | - | the sound service point (section 14.2), from inside a module's long loop. No kernel call. Called through `RR_SNDPOLL`, never bare |
| 21 | `RRSV_OPTSET` | BX = an option (`RRO_*`), AL = its value | the options record (5.3) changed: `RRO_GEN` bumped, `RRO_DIRTY` set, `RRO_DEFS` cleared, and the slot classes' options verbs called once at this frame's end (5.4); CF=1 BX out of range. No kernel call: the file is written after the bracket |
| 22 | `RRSV_LATCH` | - | the last `RRP_NOW` flip has LATCHED: at once when no flip is pending or the spine's prediction says its retrace has passed, else `FSXW_VSYNC` - which returns as that retrace begins (section 8.3). A module calls it before its first write into the page a flip left |

**`RR_SNDPOLL`** (rrabi.inc) is the one-line poll a module puts in a loop
that can run longer than a rate period - a screen drawn whole, the
cockpit's art, the renderer between its objects. It reads the spine's
SOUND-DUE word (`RR_SDUE_OFF` in `RRC_SDS`, section 9) and calls
`RRSV_SNDPOLL` only when a period is owed, so it costs ~100 cycles when
nothing is and keeps EVERY register (the flags excepted). DS must be the
module's own there, as for any service. A poll that calls is a crossing
(rule 5); there is one a rate period at most.

The INFO record is what the spine learnt at the door and what it keeps for
the debugger, read in place (`RRI_SIZE` 16 bytes):

| offset | field |
|---|---|
| 0 `RRI_FREE`, 2 `RRI_LARGE` | dw the heap's total free and its largest claim, paragraphs (`OSAPI_MEM_P` `MEMP_AVAIL` at the door; 0 if refused). The game claims nothing after launch, so they hold for the bracket |
| 4 `RRI_KIND` | db the `VID_*` kind `OSAPI_FSX_CAPS` answered |
| 5 `RRI_SND`, 6 `RRI_FM` | db `rr_sndf` (`RRSNI_*` less `SPKMUS`) and the chip, as `RRSV_SNDINFO` |
| 7 | db 0 |
| 8 `RRI_TDBG` | dd PIT counts spent inside X1's tap verb, added by the spine after every call; X1 clears it when it reads it (section 9) |
| 12 `RRI_CPARA` | dw paragraphs of the module cache filled (section 7.4); 0 = empty |
| 14 `RRI_CREAD` | dw module parts read off the DISK since launch: the cache's fills, and loads the cache could not answer |

Files resolve in the folder the game was started from. Files and the tone
are refused inside a real-mode bracket on kern_mega (section 6), except that
`RRSV_FWRITE` there answers CF=0 with AX = `RRSV_DEFER` (0FFFFh): the
request is kept - its bytes stay in the slot or shared segment they are in -
and the spine writes it after `OSAPI_FSX_RUN` returns, with a toast. One is
kept; a second replaces it. The spine knows the case without a kernel call:
CS and DS were two selectors at the door (the kernel runs protected) and are
one paragraph inside the bracket.

### 5.3 The options record and its file

The player's choices are ONE record the spine owns, `RRO_SIZE` (12) bytes at
**`RR_OPT_OFF` (162) of the spine's segment** - right after the sound-due
word (9), so a module reaches it through `RRC_SDS` as it reaches the debug
block, and a host tool finds it with no symbol map. Only the spine WRITES
it, through `RRSV_OPTSET` (a host: the mailbox's `RRMB_OPT`, 9). A module
reads it **when it changes, never in a frame** - at its INIT and at its
class's options verb - and APPLIES it to its own code and tables (5.4), so a
change takes effect on the next frame and an option that is off costs a
frame nothing.

| offset | field | values | read by |
|---|---|---|---|
| 0 `RRO_ILACE` | the backdrop interlaced (11.3.1) | 0 off, 1 on | FLT (`fl_optap`: `RRSF_ILACE` in the packet's flags), SHL's options page |
| 1 `RRO_DUST` | star dust particles | 0 = 16, 1 = 12 | FLT (`fl_optap`: `RRSC_NDUST`) |
| 2 `RRO_SOUND` | sound | 0 off (every voice keyed off, SND silent), 1 on | SND (`sn_optap`, 14.3) |
| 3 `RRO_MUSIC` | the songs | 0 off, 1 on | SND (`sn_optap`) |
| 4 `RRO_NOFACE` | the portraits' animation and the comms (13.5) | 0 ON (an older file's byte: its 0 changes nothing), 1 off | VID, VP (`vid_optap`) |
| 5..7 | room for more options | 0 | - |
| 8 `RRO_GEN` | bumped by every `RRSV_OPTSET` and `RRMB_OPT` | | a host, to see a change land |
| 9 `RRO_DIRTY` | changed since the file was read or written | | the spine, after the bracket |
| 10 `RRO_DEFS` | no file was read: the door sets the adapter's defaults | | the door |

**Every option is COSMETIC.** None reaches STATE's simulation block, its CRC
or a recording: the dust is R3D's to advance in SCENE from its own cosmetic
generator (11.3), FLT only asks for 16 or 12 of the packet's 32 particles,
and the backdrop and the sound read no tick. A recording made with any
options replays the same with any others (`rrsim.py play` has no notion of
them).

**The defaults**, with no file: the image's - interlace off, 16 particles,
sound and music on, `RRO_DEFS` 1 - and the door, once, makes **the
interlace ON when the machine draws 1bpp** (the R3D build is `RRM_R3D`:
Hercules) and clears `RRO_DEFS`. A default is not a change: it marks
nothing for the file. A file, once written, holds the player's choice for
every adapter the game later meets.

**The file** is `SYSTEM\APPDATA\REGULUS.CFG` on the instance's own volume
(SPEC.md 19.9), through `apps/os88data.inc` - Clear Skies' shape
(`apps/skies/csset.inc`, SPEC.md 88.13.9): 12 bytes, `'RRO', 1` and the
eight option bytes. **Read once, in the entry proc** (`rr_oload`): a file of
another size or magic leaves the defaults standing, a value over 1 is
clamped to 1, and a good file clears `RRO_DEFS`. **Written after
`OSAPI_FSX_RUN` returns** (`rr_osave`, the door's way out, beside the
deferred flight save) when `RRO_DIRTY` is set: never inside the bracket, so
a real-mode bracket on kern_mega, which has no file write, needs nothing of
its own, and a flight never pauses for a disk. The first write is a full
one, every later one a single sector in place (os88data.inc). The game's
disks carry the folder (`make regulusdisk`: `$(APPDATAFOLDER)`).

**Where Clear Skies differs, and why this does not.** Its F-key settings are
deliberately temporary and only its Settings page's answer is kept (SPEC.md
88.13.9). Here the F keys and the options page change the one record and
both are kept: the options are few, each a toggle, and the owner asked for
options that persist. A machine switched off in flight loses that
bracket's changes: the file is written when the bracket ends.

### 5.4 Adding an option, and what an option costs when it is off

**The cost rule (binding).** An option that is OFF costs a frame NOTHING:
no instruction a row, a rectangle, a particle, a line or a sound service,
and no test a frame either - the frame an option's off state runs is the
frame there was before the option, instruction for instruction. The one
allowance, for a module that cannot do better, is ONE test a frame; none of
the four options takes it. An option is **applied when it changes**, by the
module it concerns, and what "applied" means is one of the mechanisms
below. The rule is kept by measurement, not by reading: `tools/rrbench.py
offcost` (the recipe at this section's end).

Why it is a rule: the options commit read the record where it was used and
carried a flag through the renderer, and with every option off a frame paid
1.8-2.0k cycles on Hercules and the CGA and 1.4-3.6k on VGA (6.5) - 0.5%,
for nothing on the glass, and each further option would have added its own.
Clear Skies' rule is the same (SPEC.md 88.13.5: *a key that changes what is
drawn costs the next frame and nothing after it ... carrying the options
costs a flight nothing*); it meets it with one store a key because its
settings are bytes its frame already read. Here a module reaches the record
only through another segment, so the store became a verb.

**How a change reaches a module.** `RRSV_OPTSET` (and the host's
`RRMB_OPT`) writes the record and queues ONE request (`rr_optset`: its own
place past the queue's `RR_NREQ`, so it is never dropped, and one however
many options a frame sets). At the frame's end the spine's request loop -
which every frame already runs - reaches `rr_optgo`, which calls the
options verb of each slot class in `rr_optv` (`RRV_W1_OPTS`, `RRV_S_OPTS`:
4.2; an empty slot or a module without the verb costs `rr_mcall`'s
compare). The verb, and the module's INIT (a module loaded later applies
the record as it stands), call the module's `*_optap`, which reads the
record once and patches. **A module that never hears the verb reads no
option**: R3D and VID are told by the data they are handed (below), SHL
writes the record itself.

**The mechanisms** - each a change a module makes to ITSELF, through DS
(its image; nothing through CS, so kern_mega's protected mode is the same),
long before the patched instruction runs:

| mechanism | the worked example | off-cost |
|---|---|---|
| **a patched immediate** | FLT: FRAME's `mov byte [es:RRSC_FLAGS], RRSF_EXT` and `mov byte [es:RRSC_NDUST], FL_NDUST` are the instructions there were before the options; `fl_optap` writes `RRSF_EXT | RRSF_ILACE` or `FL_NDUST12` into their last byte (`fl_oflg`, `fl_ondu`) | 0 |
| **a verb-table entry** | SND, sound off: `sn_optap` puts `sn_svmute` (the clock kept, `SN_SLEEPMAX` answered) in its own header's `RRV_S_SERVICE` entry - the spine reads the entry at every call - after keying every voice off once; on again, `sn_service` back and the mode's song from its top. VID and VP, `RRO_NOFACE` (13.5): `vid_optap` puts the plain HUD verb in their `RRV_V_HUD` entry, or `vid_ahud` / `vp_ahud` (the faces' look, then the plain verb) | 0 a service, 0 a frame |
| **a patched operand address** | SND, music off: `sn_target`'s `mov al, [sn_want]` reads `sn_ff` (a byte holding "no song") instead; `sn_optap` then makes the next service poll | 0 |
| **a patch table, in and out** | R3D, the interlace (11.3.1): `r3_iltab` lists every word that differs between the code with no interlace and the interlace-aware code - a `CALL`'s operand (`r3_fillbox` / `r3_fillbd`, `r3_inprv` / `r3_inprvil`, `r3_bddraw` / `r3_bddrawil`, `r3_pair` / `r3_pairil`, `r3_pair` / `r3_pairend`), a `MOV CX`'s count (the histories' flag byte carried or not), `r3_lput`'s five bytes - and `r3_ilset` writes one column or the other. A build that draws a page (R3DP, R3DH: 8.3, 8.4) has no list, so no list rows, and has `r3_hswap`'s count instead: the parked page's flag is traded with the live one's only while aware, and `r3_ilframe` stays aware while EITHER page's history holds an interlaced box | 0 |
| **an existing branch as the door** | R3D learns of the interlace from the packet, not the record (the options page's preview, the exactness harness and a recording all hand it packets): `r3_draw`'s test for a producer's packet became `cmp byte [es:RRSC_FLAGS], RRSF_EXT` / `je` - the same bytes and cycles - so a packet with an option's flag FAILS it and falls to `r3_ilframe`, which patches in; while aware the compare's operand is 0FFh so every frame comes that way, and when no packet asks and no history holds an interlaced box `r3_ilframe` patches out. VID learns from the list: `RRDN_ILACE` (80h) in `RRD_NRECT` fails the cap test `vid_present` always made (`cmp al, RRD_MAXRECT` / `jbe`), and the cap's arm, `vid_over`, runs the interlaced pass | 0 |
| **a patched jump** | R3DP's planar cores: the row ends in the `jne .p` it always did (an EGA's `je` / `jmp .p`); `r3_lace` aims it (`.pj`) at the row-skip `.k`, and an odd row's entry in `r3_cvtt` there too, only while an interlaced backdrop is drawn | 0 a row (it was 13) |
| **the common case first** | SHL in flight: `or ax, ax` / `jz` on the frame's key before any key is looked at, so the F keys are searched only in a frame that has a key | -32 a frame (cheaper than before the options) |

What is NOT a mechanism: a flag byte tested where the work is done; a
count or a pointer loaded through another segment each frame; a second
pass called with nothing to do; a jump added to a row so that it can be
re-aimed.

**Adding an option**, in order:

1. **The record** (`rrabi.inc`): the next free `RRO_*` byte under
   `RRO_NOPT`, 0 or 1; `RRO_NUSED` up. The file grows nothing (it holds all
   eight bytes) and an old file reads the new option as 0, so **0 is the
   value that changes nothing** - unless the image's `rr_opt` says 1 (sound,
   music), which an old file overrides with 0: give such an option a file
   version (`rr_omagic`'s fourth byte) or make 0 its default.
2. **The default**: `rr_opt` in the spine's image; an adapter's own in the
   door (`rr_fly`, under `RRO_DEFS`), as the interlace's.
3. **The page row and the key** (15.7): a row of SHL's `sh_otab` - the
   `RRO_*`, its F key or none, its label, its NOTE's words, its two values.
   `SH_NOPT` and the page's layout follow the table.
4. **The module that acts on it**: an `*_optap` reached from its INIT and
   its class's options verb (a class without one gains `RRV_x_OPTS` after
   its last verb and a pair in the spine's `rr_optv`), using a mechanism
   above. If the module is told by data instead (a packet flag, a list
   flag), the flag must fail a test the frame already made.
5. **The reference** (`tools/rrrender.py`, `rrsim.py` if it could ever
   reach a tick - it must not: every option is cosmetic) and
   `tools/rrexact.py`'s scenes for both states and the change between them.
6. **The off-cost, measured** - before the commit:

```
python3 tools/rrbench.py snapref HEAD base     # the last commit's game, built under $RRBENCH
python3 tools/rrbench.py snap new              # this tree's
python3 tools/rrbench.py offcost base new      # frames 20-23 of the planet scene, every option off
```

   `offcost` steps those four frames INSTRUCTION BY INSTRUCTION on the
   three machines (MartyPC's cycle counter after every one; a minute) and
   prints every routine in which a frame ran a source line only one of the
   two trees has, with the lines that ran another number of times and their
   cycles a frame; it exits 1 when a routine costs 20 cycles a frame more
   than the base's, and names beside them the routines both trees have
   whole in which only one ran some line (the scene's as a rule - a
   re-orthonormalisation, an effect - but also where a helper now called
   every frame shows). Against the tree before the options it prints, on each
   machine, `SHL sh_flight -30` and nothing else over 3 cycles (the fetch
   queue's state after an instruction of another length). **With the
   pages of 8.4** (a lone Hercules runs R3DH and VID's flip; merged after
   this rule) the check was made again on the tree that has both: against
   the pages' tree, whose options were still read in place (`offcost ...
   -b poke`), every routine with an option's line in it nets LESS - a
   frame -0.7k to -0.9k on the lone Hercules, -1.5k to -1.9k on the CGA,
   -3.3k on VGA (two passes; what moves between them is the sound's phase) - and
   of the lines those four frames ran on each machine none belongs to an
   option or to the interlace (no `r3_il*`, `r3_fillbd`, `r3_inprvil`,
   `r3_pairil`, `vid_over`, `*_optap`, no read of the record or of a
   history's flag byte); against the tree before the options the CGA shows
   the pages' own three lines (`vid_vpresent`, `vid_vhud`: +115 cycles a
   frame, VID choosing its present) and nothing of an option's. `rrbench.py base
   TAG` then holds a full run's per-stage means against the stored
   `tools/rrbench.base.json`. **The bench is not cycle-exact from boot to
   boot** (the dust's seed, the sound's phase and the HUD's instrument
   differ with the host-timed walk to the game): two runs of one build
   differ by up to 130 cycles a frame at the mean on Hercules and the CGA
   and by 2.6k on VGA, whose present is the wait for the flip - so a
   plumbing cost of a few hundred cycles is INVISIBLE in the stage tables
   and plain in `offcost`, which is why the rule is held there.

## 6. The bracket, the loop, and kern_mega

### 6.1 The door and the bracket

The window's Enter key and the Game menu's Fly reach `rr_fly`, **the door**,
which does before `OSAPI_FSX_RUN` everything a real-mode bracket could not:

1. asks the parts standard for every slot's and shared segment's word
   (`op_seg`) and every slot's code selector (`op_cseg`);
2. asks `OSAPI_FSX_CAPS` for the adapter;
3. fills the MODULE CACHE when it is empty or was filled for the other slot
   V module (section 7.4) - the only disk the door reads - then loads mode
   0's modules out of it and calls their INIT;
4. `os88real_prep`: every one of those words' real-mode twin, banked.

Then one bracket: `OSAPI_FSX_RUN` with `FSXF_RATE` (divisor 32,768, 36.41
Hz) and `FSXF_REAL`, no `FSXL_` list. The rate hook adds its period count to
one word and does nothing else. Inside, `rr_main`:

1. `os88real_swap`; takes its own CS and DS afresh (SPEC.md 53.2.3);
   rewrites every loaded module's cells;
2. video: VID's `PICK` names a mode, the spine sets it with
   `OSAPI_FSX_MODE`, VID's `SETUP` fills the geometry record and draws; the
   spine copies that record into every context block;
3. the frame loop;
4. on the way out: every loaded module's EXIT, `os88real_swap`, return.
   **Every slot is empty outside the bracket.**

### 6.2 The frame loop

```
frame:
    n = rate periods since the last frame      (none: FSXW_FRAME and retry)
    n = min(n, RR_TICKCAP = 4)
    n times:  sample input; tap RRT_TICK_IN; ticks += 1;
              the mode's TICK stages; tap RRT_TICK_OUT
    the mode's FRAME stages, tap RRT_STAGE + i after the i'th
    frames += 1; tap RRT_FRAME_END
    the mailbox; the queued module and mode requests
    until quit
```

A **mode** is a row of the spine's mode table: an occupant per slot (0 =
leave the slot as it is), a list of TICK stages and a list of FRAME stages,
each stage a (slot, verb) pair, and a flag byte (`rr_modeflg`). The rows are
section 15's five (`RRMO_*` in `rrabi.inc`); between any two stages SND's
`SERVICE` runs when a rate period is owed (section 14.2).

The BIOS key ring: in a mode with `RRMF_KEYS` (all five) and slot M1
occupied, the spine DRAINS it every frame into a queue of 8 for
`RRSV_KEY` (the rest dropped), Esc included - what a key does is the mode
module's. Otherwise it carries the spine's one key: **Esc** leaves. **F10**
is the spine's in EVERY mode and is never queued: it loads DBG into slot X1,
or unloads it and sets the video mode afresh (`rr_video`), so VID's cockpit
and its caches and SHL's screen start true again (section 16). The HELD keys are sampled once a FRAME with
`OSAPI_KEY_MAP` into the input word every `TICK` of that frame receives
(section 12.1): a frame's catch-up ticks run back to back, so a sample each
would read the same keys and cost a kernel call apiece.

### 6.3 kern_mega (the K4 decision)

kern_mega is a shipped kernel and the design includes it. What is decided,
and (last bullet) what has been run:

- **The bracket asks for real mode** and runs correctly in either. In a
  real-mode bracket the spine runs in a copy of its region and every claim's
  word is exchanged for its paragraph by `apps/os88real.inc`; that is why
  rule 4 forbids a module banking a segment. Where real mode cannot be had
  (or a word has no real-mode twin) the same bracket runs in protected mode:
  segments are selectors, a slot's code is entered through its code
  selector, and nothing is read or written through CS.
- **A part READ inside a real-mode bracket is refused by the kernel**
  (SPEC.md 53.2.3: `OSAPI_FILE_READ_AT` and `OSAPI_DECOMP` are not in the
  real-mode table), so **no load inside the bracket reads the disk, on any
  kernel**: the door fills the MODULE CACHE (section 7.4) with every module
  this machine can load, expanded, and a load is a copy out of it - F10's
  DBG, a mode's module, the host's `RRMB_LOAD`. Every mode row still names
  VID, FLT, R3D, SHL and SND, so the door's mode (the title) loads all five
  and a mode change loads nothing. A load the cache cannot answer (a module
  that did not fit) is read off the disk as before: on kern_big and in a
  protected-mode bracket it works, in a real-mode bracket on kern_mega it
  fails cleanly - `RRE_READ` in the debug block, the slot left empty, the
  game running.
- **Also refused in a real-mode bracket**: `RRSV_FREAD`, `RRSV_FWRITE` (the
  spine keeps the write and makes it after the bracket: section 5.2), `RRSV_TONE`
  (`OSAPI_SND_TONE` is not in the real-mode table), and `RRSV_FMCLAIM` and
  `RRSV_FMREL` (`OSAPI_SND_FM` is not either). **What works there is the FM
  chip**, decided with SND (section 14.6): the claim is taken at the door,
  `RRSV_OPLW` is `OSAPI_DRV_CALL_AT`, which the real-mode table keeps for a
  driver the door carried low, and the spine names `DRVC_SOUND` in the
  bracket's `FSXL_` list whenever it holds the chip. A speaker-only machine
  on kern_mega is silent in a real-mode bracket.
- The package declares `OS88_HIGH | OS88_HIGHMEM`. The launch claim is over
  64KB, so it is conventional memory.
- **Nothing segment-shaped is a sum.** A segment past a claim's or a
  card's base is asked for: the slots and shared segments are the parts
  standard's (`op_seg`, `op_cseg`), and the planar mode's second page is the
  spine's `RRSV_SEGAT` (`RRG_VSEG1`, 8.1) - it was `RRG_VSEG` plus a step
  in SHL, R3D, DBG and VP, which a protected-mode bracket closed the package for
  (`#GP` at SHL's `mov es, ax`). And no module reads or writes through CS:
  VID's present did, 14 times; kern_mega completes such a write with a
  fault and a trampoline (`mega_gpfix`), so it ran - a fault per write.
  It now sets a rectangle up with DS its own and copies it with DS =
  COMPOSE, and flips ES between its tables and the card for the dust: on a
  pinned scene (MartyPC's 5150 twins) `V.PRESENT` costs 582 cycles a frame
  more on Hercules and 639 more on CGA (2.4% and 3.3% of it, 0.2% of a
  frame) - the price of the rule on the kernel that never needed it.
- **What has run** (the module cache, `RRSV_SEGAT` and VID without CS in
  this tree): **Bochs** (a 386 at 4 MHz, its VGA, 16MB; `fsx_rmode` 1, the
  spine at `[fsx_rseg]`): from C: and from a 1.44MB B:, with and without an
  SB16 - the door, TITLE, SETUP, FLIGHT with keys held, a mailbox ping, F9
  (`SAVED AT EXIT`, then `FLIGHT00.RRC` on the disk replayed by `rrsim.py
  play`), F10 in and out, Esc to the title and out, a second door reading
  no part, the window closed, no fault; VP's pages alternating (`RRD_HSEG`
  A000h and A1F4h). The same in a PROTECTED-mode bracket (a test build
  without `FSXF_REAL`; `RRD_HSEG` two selectors) and with VID on the VGA's
  mode 4 in both kinds of bracket (test builds). **86Box**'s mr286 (the
  286's CMOS-reset way in and out; `vm/at286-port` through the port, docs/
  86BOX.md) with a CGA, a Hercules and a VGA: the same session through
  `os88ui`, every bracket real mode; with a Sound Blaster the FM chip
  claimed at the door and SND writing it through `RRSV_OPLW` inside the
  bracket (55 services and 288 register pairs by a flight's 60th tick); and
  `tests/regulusflight.py herc` under `OS88_MEGA_EMU=86box`, the block equal
  to `rrsim` for 300 stepped ticks. `tools/rrprobe.py` reads the block in
  the real-mode copy while one runs. Not run: a 286 at 640KB alone (the
  machines had 4MB), an EGA, the speaker in a real-mode bracket (silent by
  design). With the W2 split (11.5) the Bochs session from C: was run
  again and nothing else: the cache held VP and R3DP alone (44,752 bytes,
  six parts read), the second door read none.

### 6.4 What a frame costs (measured once, at the integration)

MartyPC's cycle counter on the 5150 twins (4.77 MHz), over one recorded
fight - fighter against gunship, seed 7, rrsim's bot, 1,199 ticks - with the
host stepping two ticks a frame through the mailbox so both adapters fly the
same input; the guest's block equalled `rrsim` after the last tick on both.
The bot holds the enemy close and in view, so this is the heavy case; a
free run with no input (the enemy mostly out of the view) presents 24 frames
a second on either card. Mean cycles a frame:

| stage | CGA | Hercules |
|---|---|---|
| two simulation ticks | 15,047 | 15,058 |
| `W1.FRAME` | 7,197 | 7,243 |
| `W2.DRAW`: transform | 33,573 | 33,532 |
| dust step (16 particles) | 24,410 | 24,626 |
| erase | 19,602 | 28,923 |
| dust plot | 10,802 | 10,780 |
| raster | 144,630 | 193,889 |
| lines | 11,965 | 17,065 |
| dirty list | 5,503 | 5,500 |
| `V.PRESENT` | 64,483 | 92,653 |
| `V.HUD` | 7,094 | 7,340 |
| sound (speaker) | 1,771 | 2,543 |
| the spine, the keys, the mailbox | 11,175 | 11,554 |
| **a frame** | **357,315** | **450,775** |
| frames a second at the clock's 36.4 ticks a second | 13.1 | 10.3 |

The tenth of frames that cost most (the enemy filling the view) run at 10.2
and 7.7. The target is 15 and 12; the raster and the present are what stand
between, and the dust is 45,000 cycles of either.

**Again with mode 0Dh (8.3)**, the same fight and the same host-stepped
input on MartyPC's `os8088_xt_vga` (an XT at 4.77 MHz with a VGA), against
the 5150 twins re-measured by the same script on the same tree (the CGA and
Hercules columns moved since the table above: the frame-cost pass). VGA is
VP's write-mode-3 path; "EGA" is its bit-mask path run on the same VGA
(`RR_EGATEST`), which an EGA runs - MartyPC models no EGA:

| stage | CGA | Hercules | VGA | EGA path |
|---|---|---|---|---|
| two simulation ticks | 15,143 | 15,167 | 15,098 | 15,144 |
| `W1.FRAME` | 7,229 | 7,245 | 7,216 | 7,239 |
| `W2.DRAW`: transform | 30,842 | 30,803 | 30,774 | 30,887 |
| dust step | 19,707 | 19,864 | 19,758 | 19,550 |
| erase | 16,027 | 23,263 | 14,257 | 14,212 |
| dust plot | 2,464 | 2,499 | 3,028 | 3,531 |
| raster | 144,959 | 194,108 | 139,209 | 160,351 |
| lines | 16,986 | 23,263 | 16,630 | 19,289 |
| dirty list (planar: the controller at rest) | 8,422 | 9,668 | 915 | 908 |
| `V.PRESENT` (planar: the flip's retrace wait) | 37,172 | 56,551 | 36,458 | 35,633 |
| `V.HUD` | 7,393 | 7,701 | 11,405 | 11,390 |
| sound | 1,876 | 1,880 | 1,686 | 1,895 |
| the spine, the keys, the mailbox | 13,436 | 13,845 | 13,395 | 13,564 |
| **a frame** | **321,721** | **405,928** | **309,897** | **333,657** |
| frames a second (mean frame; median; the heaviest tenth) | 14.7; 14.8; 11.9 | 11.5; 11.6; 8.9 | 15.3; 14.8; 13.3 | 14.1; 13.9; 11.4 |

The CGA and Hercules frames are the base tree's to within 0.13% (321,652
and 405,423 there): the planar path costs them four per-frame tests. The
planar frame has no copy, and spends what the copy cost waiting for the
retrace the flip latches on (a 70 Hz refresh: half of 14.3 ms on average);
that wait is the lever left (a flip that did not wait, with the wait moved
to R3D's first write, would buy it back: most of a frame's first 70,000
cycles touch no page).

**Again after the W2 split (11.5) and the raster pass**, the same fight,
script and machines (the VGA column is VP's write-mode-3 path; the base's
VGA run is the 309,897 above - the door's VP test was reading the wrong
register, so a run could land in CGA's mode, which the split fixed):

| stage | CGA before | after | Hercules before | after | VGA after |
|---|---|---|---|---|---|
| `W2.DRAW` | 239,482 | 231,104 | 303,585 | 286,547 | 222,975 |
| raster | 144,965 | 138,950 | 194,263 | 181,447 | 139,229 |
| lines | 17,020 | 14,511 | 23,216 | 18,759 | 14,972 |
| **a frame** | **321,978** | **313,662** | **405,998** | **389,071** | **308,515** |
| frames a second (mean; median; the heaviest tenth) | 14.7; 14.8; 11.9 | 15.1; 15.1; 12.4 | 11.5; 11.6; 8.9 | 12.0; 12.1; 9.4 | 15.3; 16.4; 13.4 |

What bought it, all output byte-exact against `rrrender`: the 1bpp and 2bpp
cores are TWO rows (row & 1 - every ink's pattern repeats every two rows,
and `tools/rrtables.py` refuses one that does not), so an ink patches ten
sites; a span of two bytes is one word read and written; the row's end and
both edges' slopes are immediates patched into the object's core alone (four
stores an edge, against some 46 cycles a row: with four phases and both
cores patched this was sixteen stores and lost); the no-clamp core indexes
its tables from the edges directly; a line is view-tested a chunk at a time,
and a chunk wholly in the view runs a loop with the minor step in registers,
a lit line's plot one OR. A gunship's mean is 245 rows of 8 faces a frame on
Hercules, 150 on CGA; a row is still some 430 cycles, most of it the
8088's fetch of the row's 80-odd bytes of code.

### 6.5 The bad scene: the benchmark the frame rate is judged by

A frame rate is not an average: it is the BAD SCENE - a backdrop in the
view, the player turning, the enemy on screen at its normal fighting range
(the owner's two recorded flights hold the enemy inside 1 km for 96-97% of
ticks, median 250-400 m, so the near-detail ship at close to its largest is
the normal case). The benchmark is deterministic and host-stepped
(`RRMB_HOST`, `RRMB_STEP`, two ticks a frame, 240 frames): before every
step the host writes the ENEMY into STATE - a gunship, the costliest model,
AI frozen (`FS_flags` bit 0), speed 0, its range swept 500-800 hu (250-400
m), swayed round the crosshair and turning - while the player's input yaws
right throughout, pitches up and down in turn, rolls now and then, and
fires both mounts (bolts in the air, hits, effects; SND's `RRSNCF_SPKMUS`
lets the speaker play the combat song). FLT's own FRAME builds the packet,
so its dust, lines and backdrop are the game's; the area is one of the four
benchmark areas (12.6: one kind on all four horizon axes) or EMPTY. Every
frame the guest's orientation and published backdrop are checked against
`rrsim.Orient` / `area_packet` (equal on every run). MartyPC's cycle counter
at every stage boundary; a frame's whole work is from the input sample to
the end of the mailbox. The tables count only the frames that drew a
backdrop (EMPTY: all of them); "worst 10%" is the mean of the costliest
tenth of frames. The targets: 318,182 cycles (15 a second) on CGA and VGA,
397,727 (12) on Hercules - with two ticks a frame in the figure.

**The harness is `tools/rrbench.py`** (`snap` freezes a build's listings
and 360KB disks into `$RRBENCH`, default `build/rrbench/`; `all TAG -a
0,6,7` runs the three machines over those areas, `-j` at a time; `report`
and `summary` print the tables below; `-o il=1,dust=1` sets the options
(5.3) through the mailbox's `RRMB_OPT` before the fight, and with no `-o`
both are OFF whatever the adapter's default; `diff A B` is two runs stage
by stage, `offcost` and `base` the options' off-cost check (5.4); `-s SNAP` runs a snapshot under another tag; `SHOTS`
with `SHOTWHEN=beams` writes the glass of frames that drew a player's beam,
with `SHOTWHEN=cross` frames whose enemy is over the backdrop). It is a
measurement, not a suite row: a run is 240 frames, some two to four
minutes. **`tools/rrexact.py`** is 11.3's byte-for-byte check against
`rrrender` (93 pinned scenes, 21 of them interlaced: 11.3.1) and, on 1bpp
and 2bpp, of the GLASS: once VID has presented a pinned frame, the card's
view is COMPOSE's byte for byte (VID's copy, interlaced rectangles
included); both run on MartyPC's 5150 twins and `os8088_xt_vga`. Since 8.4
the lone Hercules twin draws R3DH, pinned as `hercpage` (the hidden page's
bytes, both pages); R3D's COMPOSE path is pinned on `os8088_5150_both_gla`
with `RRPRIMARY=herc` (the Hercules made the primary, so the window is on
it), and rrbench picks the listing by the build slot W2 holds.

The scene as measured now: the size curve's third tuning (the gunship 0.45
of the view's height at 250 m, 0.41 at 400 m). "Before" is that tree;
"after" is the unrolled line walks of 11.3 (the lever (f) below):

| adapter | backdrop | before: mean | worst 10% | after: mean | worst 10% | target |
|---|---|---|---|---|---|---|
| Hercules | none | 395k | 490k | 390k | 471k | 398k |
| Hercules | planet | 444k | 595k | 440k | 581k | 398k |
| Hercules | nebula | 473k | 659k | 468k | 647k | 398k |
| CGA | none | 319k | 384k | 316k | 375k | 318k |
| CGA | planet | 359k | 458k | 356k | 452k | 318k |
| CGA | nebula | 388k | 509k | 385k | 504k | 318k |
| VGA | none | 317k | 365k | 316k | 357k | 318k |
| VGA | planet | 353k | 426k | 348k | 423k | 318k |
| VGA | nebula | 379k | 487k | 375k | 481k | 318k |

Where the cycles go, after (thousands a frame, mean / worst 10%; the dust
plot is 2.5-3.2k and the dirty list 8-10k on CGA and Hercules, under 1k on
VGA, in every row):

| adapter | backdrop | 2 ticks | W1.FRAME | transform | dust | erase | backdrop raster | meshes | lines | V.PRESENT |
|---|---|---|---|---|---|---|---|---|---|---|
| Hercules | none | 16.2/16.0 | 7.6/8.8 | 31.0/31.1 | 22.8/22.9 | 20.8/31.1 | - | 187/212 | 13.7/26.6 | 54.9/77.9 |
| Hercules | planet | 16.0/16.9 | 11.8/12.9 | 35.8/36.8 | 23.0/25.3 | 23.6/36.3 | 32.6/91.8 | 184/198 | 13.7/22.5 | 62.1/95.0 |
| Hercules | nebula | 15.9/16.7 | 17.4/18.2 | 45.4/46.5 | 22.7/25.4 | 22.8/32.9 | 49.3/153 | 185/200 | 13.5/23.1 | 59.3/85.1 |
| CGA | none | 16.2/16.3 | 7.7/9.4 | 30.9/31.2 | 22.5/23.3 | 14.5/23.6 | - | 142/159 | 11.6/18.7 | 36.3/52.8 |
| CGA | planet | 16.1/17.3 | 11.9/13.7 | 35.7/36.6 | 22.8/26.0 | 16.6/24.2 | 25.3/65.4 | 140/149 | 11.4/17.9 | 41.1/61.2 |
| CGA | nebula | 15.9/16.4 | 17.4/19.5 | 45.5/46.8 | 22.7/24.6 | 16.0/22.1 | 41.2/108 | 140/150 | 11.4/19.7 | 39.8/56.5 |
| VGA | none | 16.3/17.3 | 7.7/9.0 | 31.1/31.4 | 22.3/23.1 | 14.8/17.1 | - | 142/157 | 12.3/14.5 | 38.9/51.6 |
| VGA | planet | 16.0/17.5 | 11.8/12.8 | 35.8/36.2 | 22.8/26.1 | 16.5/21.0 | 24.7/69.5 | 140/143 | 12.1/14.2 | 37.6/48.1 |
| VGA | nebula | 16.1/17.0 | 17.3/17.2 | 45.6/47.0 | 22.8/25.8 | 16.0/20.3 | 39.5/108 | 140/154 | 12.0/11.5 | 34.9/43.6 |

**How far off**: with NO backdrop the mean now meets the target on all
three (Hercules 2% under, CGA and VGA at it) and the worst tenth misses by
18% (Hercules), 18% (CGA) and 12% (VGA). A planet adds 50k on Hercules at
the mean (11% over) and 110k in the worst tenth (46% over); CGA 12% and
42%, VGA 9% and 33%. The nebula is the dearest kind: 18-21% over at the
mean, 51-63% in the worst tenth. The worst tenth was the beam frames (a
player's beam is drawn in 15% of the scene's frames, and a two-beam frame
cost 466k on Hercules before this pass, 438k after): with no backdrop 19
of the 24 costliest Hercules frames drew a beam before, 12 after - the
other 12 are the frames that follow one, erasing it and copying its pieces
to the card again. The gunship's raster (140-212k) is still the
largest item of every frame: a row is ~430 cycles (the 8088's fetch of its
~87 bytes of code), a face's set-up ~6,400 (an edge ~950, a segment ~660,
the polygon ~960), and a gunship draws 7.8 faces and 241 rows a frame on
Hercules, 144 on CGA. The levers, each measured in this scene:

| lever | saving in the bad scene | visual cost | status |
|---|---|---|---|
| discs as polygons through the mesh cores (11.3) | planet raster -49% Hercules (64k -> 33k mean, 189k -> 90k worst), -42% CGA, -46% VGA; a sun +2k (its edges cost more than its 20 rows did) | a 16-gon outline at most 2% of the radius off the circle; a planet's terminator straight | ADOPTED |
| 4 nebula blobs, not 6, shifted once in FLT | W1.FRAME -7k, transform -5k on a nebula frame | a smaller cluster | ADOPTED |
| W's re-orthonormalisation every 4th frame | W1.FRAME -1.7k on every frame | none (drift is cosmetic and slow) | ADOPTED |
| (a) a hard size cap | the separation rule (12.6) already caps a planet at 7.2 degrees: 66 x 102 px on Hercules, 40 x 48 on CGA; the polygon path costs ~1,000 an edge plus ~430-800 a row and VID ~45 a row + 40 a word for its rectangle, so each 10 rows off a planet are ~10k on Hercules | smaller bodies | the rule is the cap; `DISC_RMAX` 127 is the structural one |
| (b) interlace: even rows only (11.3.1) | measured (the options table below): the frame -9.1k at the mean and -28k in the worst tenth on Hercules in a planet frame (raster -3.8k / -15k, erase -1.8k / -9k, present -3.8k / -10k), -7.0k / -23k in a nebula frame; CGA -5.8k / -15k and -3.9k / -14k; VGA -9.3k / -20k and -6.4k / -7k (its present is the flip's wait). About half the prediction at the mean: the rows are a quarter of the backdrop's raster there, not three quarters - the discs' set-up (the N-gon's vertices, a planet's two polygons, their edges) is the rest, and a skipped row still costs its ~60-cycle step | scan-lined bodies: a dotted grid on Hercules' dither, stripes on the colour cards' solid colours | ADOPTED as an OPTION (5.3, F1): on by default on Hercules, off on CGA, EGA and VGA |
| (c) scroll-friendly spans | the interior a moving disc keeps saves bytes, not rows; a row costs ~430+ while a byte costs 28-41, so two edge spans cost MORE than the one span they replace | none | REJECTED by the arithmetic |
| (d) no backdrop under the ship | the same: rows split, bytes saved, ~3-5k at best | none | REJECTED |
| (e) 12 dust particles, not 16 (`FL_NDUST12`) | measured (the options table below): -8.0k Hercules, -7.8k CGA, -4.6k VGA at the mean with no backdrop (the dust step -4.8k, its plot -0.6k, the rest in erase, list and present), -7.2k to -7.6k on a planet frame; the worst tenth -5k to -11k | fewer stars | ADOPTED as an OPTION (5.3, F2): 16 by default everywhere |
| (f) the beams: lines wholly in the view walked UNROLLED, pieces reckoned (11.3) | a two-beam frame's lines -40% on Hercules (67k -> 41k), -34% CGA (48k -> 32k), -30% VGA (48k -> 34k); the frame -27k, -18k, -13k; the lines' worst tenth 58k -> 27k, 38k -> 19k, 23k -> 15k; the scene's worst tenth -19k, -9k, -8k with no backdrop. A beam pixel ~55-70 cycles (was ~115), a piece's box ~550 (was ~850) | none: byte-exact | ADOPTED |
| (g) the gunship's body without its two side faces (model economy) | measured (a throwaway `gunship.rrm`, the body's four other faces explicit): meshes -24k Hercules (187k -> 164k), -18k CGA, -17k VGA at the mean; the frame -24k / -25k worst on Hercules, -18k / -19k CGA, -21k / -7k VGA - 31 rows and one face a frame | the side shows between the body and a pod only from above or below at an angle: no pixel differs in half the frames, a mean 26 and at most 209 on Hercules (a black slot where a steel-blue strip was) | DECLINED by the owner (2026-12-05, from the pictures): the ship looks odd without them. Kept on record as a last resort if the other levers do not reach the target |
| (h) skip a face a nearer hull covers (the body's sides behind the pods) | exact only as a run-time test (the face's projected corners inside the pod's projected face, 16 cross products ~6k a test): it skips 35% of the side faces drawn, ~6.9k a frame on Hercules, so it nets about nothing; a test on the normal alone (no projection) has no safe threshold: the enemy sits up to 27 degrees off the view axis on Hercules and the rear of the side is covered only within 18 degrees | none | REJECTED by the arithmetic |
| (i) a cheaper row where neither edge changed its byte or mask | 9.6% of the gunship's rows on Hercules (11.9% CGA) repeat the row above's x0 and x1, so the test a row would cost more than it saves | none | REJECTED by the arithmetic |

**With the options** (5.3), the same scene on the tree that has them,
`tools/rrbench.py all TAG -o il=1,dust=1` (unnamed options off, whatever
the adapter's default). "Base" is the tree before the options, measured
again by the same script (the table above predates `RR_SIMVER` 6's +3k a
frame, 12.5.1). **With every option off a frame is the base's** (5.4): the
"options off" column differs from "base" by the bench's own noise - two
runs of one build differ by up to 130 cycles a frame at the mean on
Hercules and the CGA, 2.6k on VGA (its present waits for the flip) - and,
instruction by instruction (`rrbench.py offcost`), by -32 cycles a frame
(SHL's key test) and nothing else. Thousands of cycles a frame, mean /
worst 10%:

| adapter | backdrop | base | options off | interlace | 12 dust | both | target |
|---|---|---|---|---|---|---|---|
| Hercules | none | 392 / 475 | 392 / 473 | - | 385 / 466 | - | 398 |
| Hercules | planet | 443 / 584 | 443 / 585 | 436 / 561 | 435 / 579 | 427 / 548 | 398 |
| Hercules | nebula | 472 / 650 | 472 / 648 | 467 / 628 | 464 / 643 | 459 / 619 | 398 |
| CGA | none | 319 / 376 | 319 / 378 | - | 311 / 370 | - | 318 |
| CGA | planet | 360 / 454 | 360 / 453 | 356 / 440 | 352 / 447 | 349 / 432 | 318 |
| CGA | nebula | 389 / 509 | 389 / 510 | 386 / 498 | 381 / 502 | 378 / 490 | 318 |
| VGA | none | 317 / 355 | 319 / 366 | - | 311 / 352 | - | 318 |
| VGA | planet | 355 / 434 | 352 / 424 | 349 / 424 | 348 / 418 | 344 / 417 | 318 |
| VGA | nebula | 380 / 486 | 380 / 486 | 379 / 480 | 373 / 479 | 372 / 477 | 318 |

**What the options cost when they were read in place** (the commit that
added them; every option off, cycles a frame, from `rrbench.py`'s
per-instruction trace of the planet scene - all of it gone now, 5.4):

| site | Hercules | CGA | VGA | why |
|---|---|---|---|---|
| VID `vid_present`: three `vid_pass` set-ups, the interlaced rectangles counted | 785 | 770 | - (VP flips) | a second pass prepared and called with nothing to copy |
| VID `vid_rects`: the flag masked out of every rectangle's width | 75 | 60 | - | a test a rectangle |
| R3DP's cores: `je .e` / `jmp near .p` where `jne .p` was | - | - | 2,470 | 13 cycles a row, 193 rows a frame |
| R3D `r3_dirty`, `r3_pair`, `r3_put`: the flags set, carried and tested; the union through memory | 360 | 400 | - (no list) | a flag carried to where it was tested |
| R3D `r3_inprv`: the history's flag, a line's piece | 130 | 110 | 185 | a test a piece |
| R3D `r3_bdprep`, `r3_bddraw`, `r3_erase`: the packet's and the history's flag | 215 | 215 | 215 | three tests a frame |
| R3D the histories a word longer (`r3_draw`, `r3_dswap`, `r3_hswap`) | 45 | 40 | 137 | the flag byte cleared, copied, swapped |
| FLT `fl_frame`: the record through another segment, two values chosen | 135 | 140 | 135 | read in place |
| SHL `sh_flight`: `sh_fkey` called with no key | 100 | 100 | 100 | a search a frame |
| SND `sn_service`: the record read, two compares | 139 a service | 139 | 139 | read in place, a service (one in one to four frames here) |
| **a frame** | **~1.9k** | **~1.9k** | **~3.3k** | the bench's means said +1.8-2.0k, +1.8-1.9k, +1.4-3.6k |

Where the interlace saves, a planet frame (thousands, mean / worst 10%,
off -> on):

| adapter | backdrop raster | erase | `V.PRESENT` | a frame |
|---|---|---|---|---|
| Hercules | 33.4/93.9 -> 30.0/78.8 | 23.6/36.1 -> 22.1/31.8 | 60.4/93.9 -> 57.1/86.0 | 443.0/584.8 -> 435.6/560.8 |
| CGA | 26.1/66.6 -> 24.3/56.4 | 16.7/22.9 -> 15.7/20.2 | 40.5/59.4 -> 38.3/55.5 | 359.5/453.4 -> 355.6/439.8 |
| VGA | 25.9/64.6 -> 22.9/53.9 | 16.6/21.9 -> 15.9/20.6 | (the flip's wait) | 352.2/424.1 -> 348.8/423.5 |

And the dust (12 for 16): the dust step 22.4 -> 17.6 (Hercules, no
backdrop), its plot 2.5 -> 1.9, a frame -8k. Hercules' DEFAULT (the
interlace on, 16 particles) is 436k / 561k in a planet frame - 10% over its
target at the mean, 41% in the worst tenth; both options together take a
planet frame 16k at the mean and 37k in the worst tenth below options off
(427k / 548k). No backdrop and 12 particles meets the
target at the mean on all three (Hercules 385k, CGA 311k, VGA 311k).
(These three tables are the tree before the pages of 8.4: its Hercules is
R3D into COMPOSE, which a Hercules beside a colour card still runs. A lone
Hercules and the VGA as they stand are in "both together", below.)

**The pages without a wait** (8.3, 8.4; SPEC.md 53.10.1): a lone Hercules
draws the hidden page and flips (R3DH, no COMPOSE copy, no dirty list), and
a VGA flips without the retrace wait, waiting only when its latch has not
passed by the erase (`RRSV_LATCH`). Options off, the same 240 frames, before
(the tree without them) and after, measured in one pass with the same
kernel; thousands of cycles a frame, mean / worst 10%:

| adapter | backdrop | before | after | saved | target |
|---|---|---|---|---|---|
| Hercules (lone) | none | 395 / 477 | **362 / 427** | 33 / 50 | 398 |
| Hercules (lone) | planet | 445 / 588 | **409 / 528** | 36 / 60 | 398 |
| Hercules (lone) | nebula | 474 / 653 | **440 / 603** | 34 / 50 | 398 |
| VGA | none | 322 / 368 | **291 / 346** | 31 / 22 | 318 |
| VGA | planet | 356 / 435 | **325 / 403** | 31 / 32 | 318 |
| VGA | nebula | 386 / 486 | **356 / 465** | 30 / 21 | 318 |

Where it moved (mean, before -> after): Hercules' `V.PRESENT` 54-61k -> 2.2k
(the flip) and the dirty list 10k -> 0.7k; against them the card is dearer
to write than COMPOSE - the erase 21-24k -> 34-39k (to the byte, the bank
wrap, the card's memory), the lines 13.7k -> 16k, the meshes and the
backdrop +2-6k where they moved at all. VGA's `V.PRESENT` 37-38k -> 2.6k,
and the latch's wait 3.3-4.4k at the mean (5-24k in the worst tenth: the
frames whose erase came before the retrace). With no backdrop both now meet
their targets at the mean (Hercules 9% under, VGA 8% under); a planet is 3%
over on Hercules and 2% on VGA, a nebula 11% and 12%. A Hercules beside a
colour card, and the CGA, are unchanged (R3D and R3DC are their old images).

**Both together: where the bad scene stands** (the tree with the pages AND
5.4's options, `rrbench.py all`, the same 240 frames; one pass, one kernel).
Thousands of cycles a frame, mean / worst 10%; **bold** is the adapter's
DEFAULT (the interlace on a Hercules, every option off on the colour cards):

| adapter | backdrop | options off | interlace | 12 dust | both | target |
|---|---|---|---|---|---|---|
| Hercules (lone) | none | 362 / 426 | **363 / 426** | 356 / 421 | 357 / 421 | 398 |
| Hercules (lone) | planet | 409 / 529 | **401 / 505** | 402 / 522 | 396 / 499 | 398 |
| Hercules (lone) | nebula | 439 / 599 | **434 / 581** | 434 / 595 | 428 / 572 | 398 |
| CGA | none | **319 / 379** | 320 / 381 | 312 / 372 | 312 / 372 | 318 |
| CGA | planet | **360 / 454** | 356 / 441 | 352 / 446 | 348 / 432 | 318 |
| CGA | nebula | **389 / 511** | 386 / 498 | 381 / 501 | 379 / 489 | 318 |
| VGA | none | **288 / 336** | 289 / 338 | 282 / 332 | 283 / 326 | 318 |
| VGA | planet | **323 / 406** | 319 / 392 | 317 / 396 | 313 / 386 | 318 |
| VGA | nebula | **352 / 455** | 350 / 446 | 347 / 457 | 344 / 439 | 318 |

A second run of the options-off column on the same build gave the same
figures to 1k at the mean on every row (3k in VGA's worst tenth). Against
the pages' own table above, options off is that table's "after" less the
options' plumbing: Hercules to within 1k, VGA 2-4k under (its cores' 13
cycles a row, 5.4). At its default a lone Hercules is 9% under its target
with no backdrop, 1% over in a planet frame (27% in the worst tenth) and 9%
over in a nebula's; with 12 particles as well a planet frame meets it at
the mean (396k). The CGA is where it was (R3DC and VID's copy: 0.3% over
with no backdrop, 13% in a planet frame, 22% in a nebula's); VGA is 10%
under, 1% over and 11% over. On the page paths the interlace saves the
raster and the erase and nothing in the present, which is a flip: a planet
frame on the lone Hercules -7.2k at the mean and -24k in the worst tenth
(raster 35.5k -> 31.0k, erase 38.9k -> 36.4k), VGA -3.2k / -14k. **What the
interlace costs when it is ON and nothing is interlaced** (no backdrop in
the view): the interlace-aware frame, some 1k cycles (`r3_ilframe` and the
aware arms of the erase and the list every frame) - the price of on, which
5.4 does not bound; off it is nothing.

**What the glass shows** (MartyPC, the glass sampled once per displayed
frame - `m.advance(frames=1)`, PERFORMANCE.md Part 3.1 - across 30 pinned
frame changes each; every sampled pixel classed as the old picture's, the
new one's, or neither): on the lone Hercules BEFORE (VID's copy, not synced)
28 of 30 changes were seen half-copied in some frame (31 frames), 27 of them
with more than one boundary - the rectangles copied in turn; AFTER (the
flip) 16 of 30 were torn in one frame, each by ONE line between the two
complete pictures, and 14 changed whole. On the VGA, before and after, none
was ever mixed. No sample on either machine, before or after, held a pixel
of neither picture. The same with scenes pinned back to back, so the frame
after a flip starts at once and its erase races the latch - in it: on the
VGA RRSV_LATCH waited in 11 of 24 such frames, every erase came after a
displayed frame had ended since its flip, and no sampled row of the glass
was any scene's but a whole one's; with the wait taken out on purpose (a
scratch build) 8 of the 24 erases started before the frame did - the race is
real - though the glass hid it here: the view is the screen's top two thirds
and the beam was below it. On the lone Hercules one sampled row in 98 frames
was split mid-row, the tear.

**Wave 7's drawing: the flash, the marks and the cockpit** (11.3.2, 13.3 -
13.5; `RR_ABI` 10). The same 240 frames, the tree before them ("base") and
after, one pass each, options off but `RRO_NOFACE` (the portraits ON, the
game's default). The bad scene fires both mounts, so with `RR_SIMVER` 7 it
launches the fighter's three missiles (marks in 62 of the 239 frames) and
hits the gunship (a flash in 86); the cockpit's lock readout counts, the
warning lamp lights, the faces grimace and the comms speak. Thousands of
cycles a frame, mean / worst 10%:

| adapter | backdrop | base | after | target |
|---|---|---|---|---|
| Hercules (lone) | none | 363 / 430 | 363 / 428 | 398 |
| Hercules (lone) | planet | 411 / 538 | 412 / 537 | 398 |
| CGA | none | 320 / 385 | 319 / 381 | 318 |
| CGA | planet | 363 / 468 | 362 / 465 | 318 |
| VGA | none | 291 / 346 | 291 / 343 | 318 |
| VGA | planet | 327 / 414 | 328 / 414 | 318 |

By the packet's extension (the bench keeps `RRSC_XEND` bytes a frame now),
the mean frame of each kind, base -> after (thousands; the bench is not
cycle-exact from boot to boot - 0.1k on Hercules and the CGA, 2.6k on VGA,
which waits on its latch):

| adapter | backdrop | a missile in flight (62) | a flash (86) | neither (116) | `V.HUD`, all frames |
|---|---|---|---|---|---|
| Hercules | none | 399.1 -> 396.6 | 371.5 -> 370.2 | 346.0 -> 347.9 | 8.0 -> 10.1 |
| Hercules | planet | 459.4 -> 458.1 | 413.5 -> 411.0 | 377.3 -> 380.1 | 8.2 -> 10.4 |
| CGA | none | 347.8 -> 346.9 | 351.4 -> 349.0 | 293.2 -> 294.1 | 7.7 -> 8.6 |
| CGA | planet | 402.4 -> 401.9 | 387.0 -> 385.0 | 320.2 -> 320.3 | 7.6 -> 8.7 |
| VGA | none | 317.8 -> 318.8 | 296.1 -> 295.4 | 278.2 -> 280.3 | 12.1 -> 13.9 |
| VGA | planet | 361.4 -> 364.9 | 324.9 -> 328.4 | 303.0 -> 302.2 | 12.0 -> 13.6 |

A missile's frame is CHEAPER on the 5150 twins (the lines' stage -3.2k on
Hercules, -0.4k on the CGA: the mark replaced the missile's line, 13.6), a
flash's frame no dearer (two immediates for two loads a face, one ink an
object: the meshes' stage moved by the scene's noise), and the frame with
neither pays the cockpit's: `V.HUD` +0.9k to +2.1k at the mean in this
scene - the lock readout's letters as the seeker counts, the grimaces on
every hull hit, the lines up - which a quiet frame does not (13.6: ~0.3k
of fixed looks, ~0.15k of them the portraits' option). Over the 239
frames the mean frame moved by -1k to +1k, inside the bench's noise.

**The next levers**, in order: (g) the body's side faces (~20k, the
owner's look); then the face set-up (~6,400 a face: the edges' IMUL and
the four slope immediates patched into the core, the segment's end
immediates, the vertex scan) - some 50k of a Hercules frame, the one large
item left that changes no pixel; and the lines' pieces as VID copies them
(a two-beam frame still adds ~22k to Hercules' present: a diagonal piece's
box is two words a row where the line touches one).

## 7. The module manager

### 7.1 Loading

`rr_mload` (AL = a module id) finds the id in the spine's directory
(`rr_mdir`: id, slot, part row), EXITs the slot's occupant, COPIES the image
out of the module cache into the slot (section 7.4) - or, when the cache
does not hold it, reads the part into the slot with `op_into` - and then
checks, in this order: the magic, the
id, the slot, `image` = the part's length (`RRE_MAGIC`); the abi
(`RRE_ABI`); image + bss within the slot (`RRE_SIZE`). It zeroes the bss,
writes `ds_cell` and the context block, and calls INIT (`RRE_INIT` if that
refuses). A failure leaves the slot empty and the code in `RRDB_ERR`.

### 7.2 `op_into` (`apps/os88pinto.inc`)

`op_self`'s read (SPEC.md 20.12.9.1) without a claim: DS:SI = the part's
row, DS:DI = the file's name, AL = the table's format, ES = the destination
segment, DX = its capacity in bytes; out CX = the part's length at ES:0, or
CF=1 with AX = `OPI_E_*`. The packed stream is read into the top of the
destination and expanded down onto offset 0, so the destination must hold
the part's length plus 1,536 bytes. It reads whole sectors (SPEC.md
18.4.4.2), so it is for kern_big and kern_mega; kern_small is refused at
launch in words.

### 7.3 Adding a module

1. `apps/regulus/rr<name>.asm`, with `RR_MODULE`; an id in `rrabi.inc` if
   it is new.
2. `regulus.asm`: a lazy row at the end of the part table (and the count in
   `OS88_PARTS_BEGIN`), and a line in `rr_mdir` naming its slot and row.
3. `Makefile`: its name in `$(RRMODS)`, **in the part table's order**. (A
   module built more than once from one source, as R3D is - 11.5 - has a
   rule of its own and is left out of the pattern rule.)
4. A mode row that names it, or a request that loads it.
5. `RR_CACHE_KB` if `tools/rrbudget.py` says the cache no longer holds
   what one machine loads (section 7.4).

Nothing else changes, because modules never call each other.

### 7.4 The module cache

**Every module this machine can load is held EXPANDED in one OP_ZERO row
of the launch claim, `RR_CACHE_KB` (56) KB, filled at the door, so no load
inside the bracket reads the disk on any kernel** (6.3). Its word is in
`rr_segd` after the shared segments and in `rr_rlist`, so a real-mode
bracket on kern_mega reaches it at its paragraph; it is not a shared
segment and no module sees it.

- **The fill** (`rr_cfill`, the door, before mode 0's loads; slots are all
  empty there): every directory row that is this machine's (`rr_mine`: a
  module with no alternate always; of slot V's VID and VP, and of slot
  W2's R3D, R3DC, R3DP and R3DH - 11.5 - the ONE `rr_mapid` answers with) is
  read with `op_into` INTO ITS OWN
  SLOT, which is the read buffer it always was, and its image copied to the
  cache's next paragraph. `rr_cdir` keeps, per directory row, the image's
  paragraph in the cache and its length (0FFFFh: not held). Rows are filled
  in part order, which is the file's, so the door's reads walk the file
  forwards. A row that does not fit, or whose read fails, is not held; its
  load reads the disk then, as before the cache.
- **The key** is `rr_r3id`, the R3D build, which names the whole set (R3DP
  goes with VP, the other two with VID): a door whose build differs from
  the one the cache was filled for (`rr_cfor`; the window moved to another
  display) empties it and fills it again. Otherwise the cache is filled ONCE for the
  window's life: every door after the first reads no disk at all.
- **A load** is the cache's image copied to the slot (`rep movsw`), then
  section 7.1's checks, the bss zeroed and INIT. The cache is never written
  after the fill: a module that patches its own code (R3D, 11.3) or converts
  its tables in place (INIT) does so in its SLOT, and the next load starts
  from the pristine image.
- **Why expanded and not packed**: the packed parts one machine loads are
  31-33KB against 45-46KB expanded, but a packed cache needs a decoder
  inside the bracket, where
  `OSAPI_DECOMP` is refused on kern_mega - `kernel/lz.inc`'s LZB with its
  E8 filter, which is `.cold` section code and roughly a kilobyte in a
  spine that has no sections - and LZB costs ~200 cycles a byte on the
  5150, so R3D's 17KB would be most of a second's pause where the copy is a few
  hundredths. 15KB of the 448KB ceiling buys both back.
- **The bound**: the cache is one segment, so it is at most 64KB, and
  `tools/rrbudget.py` fails the build when the images one machine caches -
  every module, paragraph-rounded, but of the alternate slots (`ALT_SLOTS`,
  V and W2) only the PAIR a machine loads (`MACHINES`: the door's
  `rr_r3id` names it) - pass `RR_CACHE_KB`; the gate's figure is the dearest
  machine's. What each machine holds, of the 57,344 (Wave 7's cockpit, 13):

  | machine | slot V | slot W2 | cached | of the cache |
  |---|---|---|---|---|
  | a lone Hercules (8.4) | VIDH | R3DH | 54,816 | 95.6% |
  | a Hercules beside a colour card | VIDH | R3D | 54,864 | 95.7% |
  | CGA | VIDC | R3DC | 51,936 | 90.6% |
  | VGA, EGA (mode 0Dh) | VP | R3DP | 54,736 | 95.5% |

  (Before Wave 7's drawing the gate's figure was 54,592 - 95.2%: VID with
  R3DP, the largest of each set, a pair no machine loads. The VID split,
  13, took the dearest machine to 52,416 (91.4%) and the per-machine bound
  took the pairing no machine loads out of the figure; the flash and the
  marks, 11.3.2, then added 0.5KB to each R3D build and the cockpit's
  readout, portraits and comms, 13.5, 1.9KB to VIDH, 2.4KB to VP and 2.2KB
  to VIDC. The portraits' and comms' DATA is not here: it is
  `REGULUS.ART`, in TABLES. The cache did not need to grow: 2.5KB is left.)
  Earlier: the gate's figure was 50,800 (88.6%), VID with R3DP.
  (The Hercules pages of 8.4 added VID's flip, its second page's caches and
  the shared page code - VID +537 bytes of image - and R3DH, which is
  smaller than R3DP, so the gate's figure rose by VID's growth alone.)
  (The options of 5.3 added 1.3KB across the cached modules - SHL 719 bytes,
  R3D 402, VID 155, SND 78, FLT 24 - and making them cost nothing when off,
  5.4, 0.4KB more: R3D 285 (R3DH 150: it keeps no list), VID 60 - and the
  cache did not need to grow. The
  areas, 12.6, added 1.5KB to FLT; the polygon discs, 11.3, took 2.3KB of
  half-width tables out of every R3D build.) `RRI_CPARA` and `RRI_CREAD` (5.2) say what
  it holds and how many parts were read off the disk.
- **Measured on the 5150** (MartyPC's twins, the 360KB disk, guest seconds
  off the cycle counter and the FDC's own counts; the tree before the cache
  against this one, the same kernel and system disk):

  | | Hercules before | after | CGA before | after |
  |---|---|---|---|---|
  | the first door (Enter to the first frame) | 6.65 s, 9 reads, 72 sectors | 5.90 s, 8 reads, 64 sectors | 6.15 s, 8 reads, 66 sectors | 5.57 s, 7 reads, 64 sectors |
  | F10, DBG in | 0.40 s, 0 reads (the kernel's sector cache) | 0.35 s, none | 0.73 s, 1 read, 7 sectors | 0.13 s, none |
  | every later door | 4.62 s, 3 reads, 29 sectors | 1.67 s, none | 3.83 s, 2 reads, 21 sectors | 1.33 s, none |

  The first door reads DBG as well and is still the faster: the parts are
  read in the file's order, where the mode row's order (VID, FLT, R3D, SHL,
  SND) seeked back. So the cache is the path on every kernel, the 5150's
  included; what it costs is 56KB of the launch claim, which raises the
  smallest machine the game starts on by that much.

## 8. Video

### 8.1 The geometry record (`RRG_*`, 32 bytes)

Filled by VID at `RRV_V_SETUP`, copied to every module. The simulation
never reads it.

| offset | field |
|---|---|
| 0 `RRG_MODE` | db the `FSXM_*` id; `RRG_NOMODE` (FFh) before a mode is set |
| 1 `RRG_FMT` | db `RRF_1BPP` 1, `RRF_2BPP` 2, `RRF_PLANAR16` 4 |
| 2 `RRG_FLAGS` | db `RRGF_FLIP` 1 = presents by page flip; `RRGF_VGA` 2 = the card has write mode 3 and a DAC (clear on an EGA) |
| 3 `RRG_GEN` | db bumped at every mode set |
| 4 `RRG_VSEG` | dw the card's frame buffer segment |
| 6 `RRG_SW`, 8 `RRG_SH`, 10 `RRG_SSTRIDE` | dw the screen in pixels, card bytes a row |
| 12 `RRG_VX`, 14 `RRG_VY` | dw the 3D view's origin on the screen, pixels |
| 16 `RRG_VW`, 18 `RRG_VH` | dw the view, pixels and rows |
| 20 `RRG_VSTRIDE` | dw COMPOSE bytes a view row |
| 22 `RRG_FX`, 24 `RRG_FY` | dw focal lengths in pixels; FY/FX is the pixel aspect |
| 26 `RRG_VXB` | dw the view's origin in card bytes from a row's start |
| 28 `RRG_BANKS`, 29 `RRG_PAGES` | db |
| 30 `RRG_VSEG1` | dw the SECOND display page's segment when `RRGF_FLIP` (mode 0Dh: page 4, 32,000 bytes on, on a VGA and page 1, 8,000 on, on an EGA - 8.3; a lone Hercules' page 1, B800h - 8.4; each asked of the spine with `RRSV_SEGAT`); 0 = one page. Never `RRG_VSEG` + a step: under kern_mega's protected mode a segment is a selector |

Wave 0's rows (start values; the combat plan's D3 tunes them):

| adapter | mode | format | view | VSTRIDE | FX, FY |
|---|---|---|---|---|---|
| Hercules | `FSXM_HERC` | 1bpp | 448x208 at (136, 16) | 56 | 448, 289 |
| CGA, EGA | `FSXM_CGA320` | 2bpp | 256x128 at (32, 8) | 64 | 256, 213 |
| VGA, EGA | `FSXM_VGA0D` | planar | 256x128 at (32, 8) | 40 (the card's) | 256, 213 |

The first two rows are VID's; the third is VP's (8.3), which the door loads
into slot V in VID's place on a VGA or an EGA that offers mode 0Dh. On that
row `RRF_PLANAR16` means **no COMPOSE pixels**: `RRG_VSTRIDE` is the card's
stride and `RRG_VXB` the view's first byte in a row, because R3D draws
straight onto the card. VID's Hercules row on a LONE Hercules (8.4) is the
same row with `RRGF_FLIP` and `RRG_VSEG1` set: R3DH draws straight onto the
card too, and reads `RRG_VSTRIDE` (56) only as the row's check.

### 8.2 COMPOSE and the dirty list

```
+0       db nrect                 RRD_NRECT, 0..22
+1       db ndust                 RRD_NDUST, 0..80
+2       22 x (db xb, y, wb, h)   RRD_RECT: x and width in COMPOSE BYTES, y and h in rows
+90      80 x (db xb, y)          RRD_DUST: single bytes
+250     db nlrect                RRD_NLRECT, 0..136
+256     the pixels               RR_COMP_PIX: row y at 256 + y * RRG_VSTRIDE
+0x3800  136 x (db xb, y, wb, h)  RRD_LRECT: the lines' and the marks' pieces, after the pixels
```

The renderer **rewrites** the list every frame. VID copies each listed
rectangle (both lists) and byte from COMPOSE to the card through a table of
card row offsets (the bank interleave lives there and nowhere else) and
leaves the list alone. Coordinates are in the view and are trusted: the
renderer is ours. VID copies whole WORDS: a rectangle of odd width takes the
byte on its left as well (on its right at the view's left edge - the stride
is even). That is harmless because COMPOSE holds the whole frame, so any
byte of the view copies true; and VID steps the CGA's and the Hercules'
interleave a bank cycle at a time, with no test a line.

**An INTERLACED rectangle** (11.3.1: the backdrop's, under `RRSF_ILACE`) has
`RRDR_ILACE` (80h) set in its `wb`, an EVEN `y`, and `h` the number of rows
it copies: `y`, `y + 2`, ... `y + 2(h - 1)`. They are the list's LAST, and a
list that holds any has **`RRDN_ILACE` (80h) set in `RRD_NRECT`** - the count
is the other seven bits. That is VID's door (5.4): `vid_present` always
compared the count with `RRD_MAXRECT`, a flagged count fails it, and the
arm it falls to (`vid_over`) copies the interlaced rectangles - their row
loop, COMPOSE's step two rows, the flag out of each width for the copy and
back after it - and hands the whole ones back. A list with none takes the
path there was before the option, test for test. The view's `VY` is even on
both of VID's rows, so those are screen rows of one parity: on the CGA all
in bank 0, a card line apart (`vid_rci`: one `add` a row); on Hercules banks
0 and 2 in turn (`vid_rhi`: `+4000h`, and past 8000h back by `8000h - 90`).
COMPOSE's step is a row more. The row table's generic loop (a card neither
interleave describes) copies all `2h - 1` rows instead, which is as true.
Nothing else in the list is interlaced. The interlaced rectangles are listed
LAST, after every other one (R3D keeps them aside, `r3_ilr`), and a line's
piece inside one is still listed (`r3_lput` looks at the first `r3_nfull`
rectangles alone): its odd rows are not in that copy.

### 8.3 The planar present (VP, mode 0Dh)

Mode 0Dh has eight 8,000-byte pages on a VGA and two on an EGA (SPEC.md
53.4, 53.10). The game uses two: pages 0 and 4 on a VGA, pages 0 and 1 on an
EGA - segments `RRG_VSEG` and `RRG_VSEG1` (32,000 or 8,000 bytes on, VP's
`vid_pg1`). One is on the glass, the other is HIDDEN.

- **COMPOSE carries no pixels and no list.** Its header holds VP's
  `RRD_HSEG` (dw at 252: the hidden page's segment) and `RRD_DREW` (db at
  254). R3D's `DRAW` draws the frame into `RRD_HSEG` and sets `RRD_DREW`;
  VP's `PRESENT` then calls `RRSV_PAGE` for that page, makes the other page
  the hidden one and clears `RRD_DREW`. A frame R3D did not draw (a pinned
  packet already drawn, 11.2) is not flipped to, so the glass never goes
  back a frame. The present and the two pages are rrvidhud.inc's
  (`vid_fpresent`, `vid_single`, `vid_fhud`), shared with VID's Hercules
  pages (8.4).
- **ON A VGA THE FLIP DOES NOT WAIT** (`RRP_NOW`, SPEC.md 53.10.1). The flip's
  wait was the whole of the present - 37-38k cycles of a frame, half a
  70 Hz refresh - and a CRTC latches the start address at the next vertical
  retrace whatever the caller does meanwhile. So `PRESENT` writes it and
  returns, and **the first write into the page left** - R3DP's erase, at
  `r3_t_latch` - asks `RRSV_LATCH` first, which waits only when the latch
  has not happened yet. The spine PREDICTS it (`rr_sv_latch`): the retrace's
  period, measured once a bracket over 8 retraces (`FSXW_VSYNC` returns as
  one begins) and refined over the span of every later wait, and the time
  of the last retrace it saw put the latch at the first retrace after the
  flip; the page is free when the clock (`rr_clock`, the PIT) is past that
  by 0.5 ms. The prediction errs late - its anchor is read after the poll
  that saw the retrace - so it can wait when it need not and never the
  reverse; a span past 0.9 s since the last anchor is not trusted, and a
  card with no steady retrace (a measured period outside 6.7-25 ms) waits
  every time. Measured (6.5): the wait is 3-4k cycles a frame at the mean,
  where the flip's was 37-38k. **Page 4, not page 1**: its start address is
  7D00h, whose low byte is page 0's, so the kernel's two `out`s (high, then
  low) cannot be latched half written; page 1's (1F40h) could, for one
  refresh. **An EGA keeps the waiting flip on pages 0 and 1** (two pages is
  what it is promised). VP's HUD runs BEFORE the present (the mode table,
  15) so it draws the hidden page, never the one just left; in a frame R3D
  did not draw it asks `RRSV_LATCH` itself.
- **One page, when the flip is refused.** VP's `SETUP` asks `RRSV_PAGE` for
  page 0, which is already on the glass; a kernel that does not flip mode
  0Dh refuses (one older than SPEC.md 53.10's mode 0Dh arm did, and the view
  stayed black: every frame went to a page nobody saw), and so does
  `FSI_PAGES` < 2. VP then makes the page ON THE GLASS the one `RRD_HSEG`
  names, for good, and `PRESENT` only clears `RRD_DREW`; a flip refused
  later does the same and loses that one frame. R3D and the HUD need
  nothing: each swaps its history only when the page it is handed changes,
  so a page that never changes is one set, true of the last frame. The
  sixteen colours stay; the erase and the draw are visible on the glass
  (no retrace pacing), which is the price of a fallback and not a mode the
  game chooses. `RR_FLIPTEST=n` builds a VP (or a VID) whose flip is
  refused after n.
- **Each page keeps its own history** (CLAUDE.md, *Damage history belongs to
  each VRAM page*): R3D erases on the hidden page what IT showed - its
  boxes, line pieces and dust from two frames ago - not last frame's. R3D
  keeps two sets of that history and swaps them when `RRD_HSEG` is not the
  page the live set belongs to. VP's instruments keep a cache set a page in
  the same way, and redraw on the hidden page before the flip (13.3).
- **Everything outside the view is on both pages.** VP puts the cockpit art
  on page 0 and copies it to the other page with write mode 1 at the mode
  set; SHL draws its screens at `RRG_VSEG` and again at `RRG_VSEG1` (15.2),
  and DBG's overlay likewise (16) - on the page on the glass as well, with
  the same bytes on each, which is a drawing in progress on the glass as it
  always was on every adapter, never the hidden page's frame.
- **The graphics controller's resting state** between verbs is write mode
  0, read mode 0, set/reset disabled, bit mask FFh, map mask 0Fh, so a byte
  written to the card is colour 15 (white) where its bits are set: SHL's
  1bpp drawing needs nothing more. A verb that changes the state restores
  it before it returns.
- **Colour.** A pixel is a Regulus-16 role (`tools/rrtables.py`); white is
  role 15 and black 0. On a VGA, VP sets the attribute controller's sixteen
  palette registers to 0..15 and the DAC's first sixteen entries to
  Regulus-16; on an EGA the palette registers take each role's nearest of
  the card's sixteen (`rr_pal_ega`). A face's ink (material x 8 + shade) is
  the role `rrtables.INK_P16` names: the models' materials ARE their 16-colour
  palette, so no model carries a second one.
- **The span.** A solid span's middle bytes are one `REP STOSB` with the
  colour in set/reset: one write covers eight pixels in all four planes. Its
  end bytes are masked: on a VGA in write mode 3 (the byte written is the
  mask; the colour is set/reset), on an EGA through the bit mask register
  (write mode 0). `RRGF_VGA` picks the path; the EGA one runs on a VGA too.
- **D6, measured** (COMBAT-PLAN 2.1; MartyPC's cycle counter, 72 pinned
  poses of the four ships at 150 m to 6 km, the raster stage fitted to
  rrrender's counts): a VGA's row costs **476 cycles**, a middle byte 41, a
  polygon 5,000 and an object's set-up 18,800; the EGA path's row **621**
  (its three port writes) and its middle byte 57. The CGA core's row,
  writing COMPOSE in RAM, is 472 and its middle byte 28 (over three times
  as many). So the planar core's raster is the CGA one's within 4%, with no
  copy after it, and **Tier A's colour is 16** (the 4-colour fallback is
  not needed): a mean frame of 15.3 a second on the VGA, 14.1 on the EGA
  path (6.4).
- **On kern_mega** (6.3): `RRSV_PAGE` is `OSAPI_FSX_PAGE`, which the
  real-mode bracket's table keeps (SPEC.md 53.2.3), and the pages flip there
  and in a protected-mode bracket, where page 1 is the spine's window
  (`RRSV_SEGAT`). R3DP (11.5) patches its own cores' immediates, its call
  sites and its line walks' table through DS (11.3): in a real-mode bracket
  DS is CS's paragraph, in a protected-mode one the slot's data selector, a
  writable alias of its code. `RRP_NOW` is `FSXP_NOW` in either bracket, and
  `RRSV_LATCH`'s clock is the spine's own (`rr_clock`, the rate hook's
  periods and channel 0's count), which a real-mode bracket keeps.

### 8.4 The Hercules pages (VID and R3DH, a lone Hercules)

A Hercules has two 32KB pages, B000h and B800h, and **a lone one flips to
page 1** (SPEC.md 53.10: the kernel refuses it beside a colour card, whose
memory B800h is). On that machine the game draws the way VP does: **R3DH
(11.5) rasterises straight into the HIDDEN page and PRESENT is a flip** - no
COMPOSE pixels, no dirty list, no copy. On every other Hercules (one beside
a colour card: os8088_5150_both, a VGA with a Hercules beside it) the door
loads R3D and VID copies COMPOSE to the card, as before.

- **The door's choice is the kernel's answer.** `OSAPI_FSX_CAPS` sets
  `FSXC_PAGE1` (SPEC.md 53.10.2) for a Hercules whose page 1 `fsx_page` will
  grant; the door loads R3DH (`rr_r3id`) on that bit, R3D without it, and
  VID's `PICK` keeps the same bit (`vid_p1`) and presents by flipping on it.
  The module cache holds the build the door picked (7.4).
- **Page 1 is a segment of its own** (`RRSV_SEGAT`: B000h + 800h paragraphs,
  a sum in real mode, the spine's window under kern_mega's protected mode),
  so both pages have the same OFFSETS, 0..7FFFh, and the row arithmetic
  below needs no page in it. VID turns page 1's decode on (a flip to page 0,
  which is on the glass: the kernel writes 3BFh = 3) BEFORE it copies the
  cockpit there - the mode set clears page 0 alone and decodes page 1 not at
  all, so a copy before it goes nowhere - then copies all 32KB of page 0 to
  page 1 (eight 4KB pieces, a sound poll between).
- **The flip does not wait** (`RRP_NOW`): bit 7 of 3B8h is an address line,
  not a latched register, so the new page is scanned from the next
  character on. A flip in mid-refresh shows one tear line between two
  COMPLETE pictures for one 50 Hz frame; nothing is ever drawn on the page
  on the glass. The wait would buy only that line's place, at a spin of
  half a refresh on average (~48k cycles). Measured (6.5): of 30 pinned
  frame changes on MartyPC's lone Hercules, 16 were torn in one displayed
  frame (one tear line each) and the other 14 changed whole; no pixel of
  any sampled frame showed anything but the old picture or the new one.
- **R3DH's row step.** A screen row Y is at (Y & 3) x 2000h + (Y >> 2) x 90:
  a row down is a BANK, 2000h, except from bank 3, where it is 2000h -
  8000h + 90. With both pages at offsets 0..7FFFh, adding the bank to a
  bank-3 row is the one way to reach 8000h, so the SIGN says when to wrap:
  `add` then `jns`, a `sub` of 7FA6h on one row in four (`R3HSTEP`). The
  view's VY is 0 mod 4 (16; R3DH refuses another), so a view row's bank is
  its own y & 3 and the raster cores' even phase never wraps; the odd phase,
  the interlace's skip stub (11.3.1), the erase (`r3_fillbox`, a bank a row
  or two interlaced), the vertical line and the untested and unrolled line
  walks (whose rows are on the screen) take the sign test. A TESTED walk
  may run off the screen, where the sign means nothing, so it steps by the
  new row's bank out of a table (`R3YT`, `r3_hstdn` / `r3_hstup`): modular,
  true for any row. A walk's first byte and an unrolled walk's last are
  reckoned from the row (`r3_hrow`), not by a multiple of a stride.
- **The rest is VP's shape** (8.3): R3DH keeps its history by page
  (`rr3dp.inc`'s `r3_pbeg`, `r3_hswap`, `r3_pend`), erases exactly to the
  byte (the byte after the view's last is the cockpit's), keeps no list,
  and marks `RRD_DREW`; VID's HUD draws the hidden page BEFORE the flip
  with that page's caches (`vid_fhud`, 13.3); SHL and DBG draw on both pages
  (`RRG_VSEG1`); a flip refused - at the start or later - is ONE PAGE
  (`vid_single`), the view drawn on the glass. **EXIT puts page 0 back**
  (`vid_fexit`, VID's and VP's EXIT verb, reached while the bracket stands):
  the kernel restores the desktop's mode, not the page a package left
  selected (SPEC.md 53.10), and a lone Hercules that left on page 1 - one
  exit in two - came back to a desktop showing the game's last frame. The interlace (11.3.1) is the
  cores' skip as on 1bpp COMPOSE: an odd row is not drawn, an even box is
  erased on its even rows. Its code is patched in and out as everywhere
  (5.4: `r3_iltab`, the page builds' rows), each page's history carrying its
  own flag; VID's flip reads no list, so `RRDN_ILACE` (8.2) never reaches
  it, and a frame with every option off runs no instruction of either.
- **What it costs where it draws** (6.5): writing the card is dearer than
  writing COMPOSE in RAM - the erase +13-15k cycles a frame (to the byte,
  the wrap, the card's memory), the raster +2-6k, the lines +2k - against
  the copy (-52k to -59k) and the dirty list (-9k) it removes: -33k to -36k
  a frame at the mean.
- **Exact**: `tools/rrexact.py MACHINE hercpage` pins every scene of 11.3 on
  the lone Hercules and compares the hidden page's view rows, B000h's and
  B800h's alike, with `rrrender`'s `Frame.card()` - the 1bpp frame as the
  card holds it - byte for byte, interlaced scenes included, and fails if
  either page went undrawn.

## 9. The debug block, the taps and the mailbox

**64 bytes at offset `RR_DBG_OFF` (96) of the spine's segment**, right after
the header and the icon, so a host tool finds it through the package's
window with no symbol map.

| offset | field |
|---|---|
| 0 | db `'RRDB'` |
| 4 `RRDB_ABI`, 5 `RRDB_MODE`, 6 `RRDB_FLAGS`, 7 `RRDB_ERR` | db; flags are `RRDF_BRACKET` 1, `RRDF_DBG` 2, `RRDF_REC` 4, `RRDF_PM` 8; the error is the last `RRE_*` |
| 8 `RRDB_TICKS`, 12 `RRDB_FRAMES` | dd, since the bracket began |
| 16 `RRDB_SPINE` | dw the spine's data segment |
| 18 `RRDB_SEGS` | 5 x dw: STATE, SCENE, COMPOSE, TABLES, MODELS |
| 28 `RRDB_SLOTSEG` | 7 x dw: a slot's data segment, 0 when empty |
| 42 `RRDB_SLOTID` | 7 x db: its occupant's id |
| 49 `RRDB_FSXM` | db the mode, FFh outside the bracket |
| 50 `RRDB_CROSS`, 51 `RRDB_NTICK` | db: crossings and ticks of the last frame |
| 52 `RRMB_CMD`, 53 `RRMB_SEQ`, 54 `RRMB_ARG0`, 56 `RRMB_ARG1`, 58 `RRMB_RES0`, 60 `RRMB_RES1` | the mailbox |
| 62 `RRDB_TRACE` | dw |

**The sound-due word** (`RR_SDUE_OFF` = `RR_DBG_OFF` + `RRDB_SIZE`, 160,
a dw right after the block): the rate periods the hook has counted that the
sound service point has not yet taken (section 14.2). The hook adds to it;
the service point zeroes it; a module reads it (`RR_SNDPOLL`) and never
writes it.

**Taps.** While slot X1 or X2 is occupied the loop calls their tap verb with
AL = `RRT_TICK_IN` 0, `RRT_TICK_OUT` 1, `RRT_STAGE` + i (2..) after the i'th
frame stage, `RRT_FRAME_END` 15, and AH = the stage just run, `slot << 4 |
verb`, after a stage (0 for the other taps). With both empty a tap is a test
and a not-taken branch.

**The clock.** While X1 is occupied the spine TIMES the loop for it. The rate
hook counts its periods into a word of its own, and `rr_clock` makes a 32-bit
count of PIT counts (838 ns; four 4.77 MHz cycles) out of that word and
channel 0, which the bracket's `FSXF_RATE` runs in mode 2 at `RR_RATE_DIV`:
`periods * 32768 + (32768 - count)`, read the way `apps/os88pit.inc` reads
its pair (the word before and after the latch, and the PIC's IRR for a reload
not yet counted). `os88pit.inc`'s `pit_now` itself is wrong inside an
`FSXF_RATE` bracket (its own header says so). X1's tap verb then receives,
besides AX and DX, **SI = the low and DI = the high word of the counts since
the previous X1 tap RETURNED, less the sound service's**, and **CX = the
sound service's counts** in that interval (`rr_sndpt` is timed around its
call). So the debugger's own time is in no stage: the spine adds it to
`RRI_TDBG`. A tap's interval is the stage it follows (`RRT_STAGE` + i), the
simulation tick (`RRT_TICK_OUT`), or the spine: the mailbox, the requests,
the wait for a rate period and the key sample (`RRT_TICK_IN`,
`RRT_FRAME_END`). The interval before X1's first tap is meaningless.
With X1 empty none of this runs. With it home, the two reads around a tap are
in `RRI_TDBG` with the rest of DBG's cost, and one of the two around a sound
service is in `SND`'s figure.

**The mailbox.** The host writes the arguments, then a non-zero `RRMB_CMD`.
The guest runs it at the frame's end, writes the results, zeroes `RRMB_CMD`
and increments `RRMB_SEQ`; the host waits for `RRMB_SEQ` to change, on the
guest's tick counter. It answers inside the bracket only. Commands below
`RRMB_DBG0` (16) are the spine's: `RRMB_PING` 1 (RES0 = ARG0 + 1, RES1 =
ticks), `RRMB_QUIT` 2, `RRMB_LOAD` 3 (ARG0 = a module id; RES0 = 0 or an
`RRE_*`), `RRMB_UNLOAD` 4 (ARG0 = a slot; slot X1 is unloaded as F10 does,
the video set afresh), `RRMB_MODE` 5, `RRMB_HOST` 6 (ARG0
= 1: the host drives the simulation - `RRDF_HOST` is set and the loop runs no
tick off the clock; 0: the clock again) and `RRMB_STEP` 7 (ARG0 = an input
word, ARG1 = n: n ticks with that input, now; RES1 = ticks) and `RRMB_OPT` 8
(ARG0 = an option, ARG1 = its value: `RRSV_OPTSET`'s change, not marked for
the file - **a host never pokes the options record**, whose modules would
not hear of it, 5.4). The rest are
DBG's to answer at its own tap (section 16.3); with X1 empty they answer
`RRMB_NONE` (FFFFh).

`tools/rrprobe.py` is the host side: `Probe(m).block()`, `.text()`,
`.wait_ticks(n)`, `.command("ping", 41)`, and the same from a shell.

## 10. Building

`make regulus` assembles the spine and each module separately, runs
`tools/rrbudget.py`, and stitches `build/regulus.o88` with
`tools/os88pkg.py --part`, compressed. `make regulusdisk` puts it on a disk
of its own in the four geometries (`build/regulus{,720,120,360}.img`). The
package is on demand: it is not in `all` and on no shipped disk.

## 11. SCENE and the renderer (R3D)

### 11.1 The packet (`RRSC_*`, at offset 0 of SCENE)

`tools/rrrender.py`'s scene dict as bytes. `rrrender.pack_scene` and
`unpack_scene` read the layout out of `rrabi.inc`, so it is written once.
View space: x right, y down, z forward; lengths in half-metres, unit vectors
in s2.14; an ink is `material * 8 + shade` (`tools/rrtables.py`).

| offset | field |
|---|---|
| 0 `RRSC_FLAGS` | db `RRSF_EXT` 1: a producer owns the packet; `RRSF_ILACE` 2: the backdrop INTERLACED (11.3.1) |
| 1 `RRSC_NOBJ` | db objects, 0..`RRSC_MAXOBJ` (2) |
| 2 `RRSC_SEQ` | dw the producer bumps it with every packet it writes |
| 4 `RRSC_DRAWN` | dw R3D writes the `RRSC_SEQ` it drew |
| 6 `RRSC_LIGHT` | 3 x dw, s2.14, toward the light |
| 12 `RRSC_OBJ` | 2 x `RRSO_SIZE` (28): db `RRSO_MODEL` (`RRMDL_*`; any other value holds the place and is not drawn), db `RRSO_LEVEL` (0 near, 1 mid, 2 far), 3 x dw `RRSO_CENTRE`, 9 x dw `RRSO_BASIS` (the model's X axis x, y, z in view space, then Y, then Z), dw `RRSO_RANGE` (u16) |
| 68 `RRSC_BD` | the backdrop, `RRSB_SIZE` (68): db `RRSB_KIND` (`RRBD_NONE`, `_SUN`, `_PLANET`, `_NEBULA`), db `RRSB_NBLOB`, db `RRSB_NIGHTX`/`NIGHTY` (a planet's night side: its DIRECTION on the screen, away from the light, s.7), db `RRSB_NIGHTINK`, then 6 blobs of `RRSD_SIZE` (10): 3 x dw direction, dw radius (tangent 4.12), db ink |
| 136 `RRSC_NDUST`, 137 `RRSC_NLINE` | db counts: the dust the producer wants (0..32), the lines |
| 138 `RRSC_DUST` | 32 x (dw x, dw y, db layer, db 0): the dust's STATE, R3D's to advance - x, y in 1/64 view pixel from the view's centre, layer 0..7 far to near |
| 330 `RRSC_LINE` | 8 x (dw x0, y0, x1, y1 view pixels, db ink, db 0) |
| 410 `RRSC_MOVE` | dw half-metres flown forward since the producer's previous packet (negative: backward) |
| 412 `RRSC_YAW`, 414 `RRSC_PITCH`, 416 `RRSC_ROLL` | dw turned since then, 1/65536 turn: nose right, nose up, right wing down (R3D clamps each to +-2048) |
| 418 `RRSC_DSEED` | dw the dust's cosmetic generator, R3D's to keep; 0 = scatter the field afresh |

`RRSC_SIZE` is 420 of SCENE's 2KB: what R3D copies. **The extension**
(`RR_ABI` 7) follows it, so nothing above moves; FLT writes it (12.4) and
R3D draws it (11.3.2):

| offset | field |
|---|---|
| 420 `RRSC_FLASH` | db x 2, by object: frames left to draw the object in its FLASH ink (a hit on it, `FL_FLASHN` = 2 frames); 0 = lit as usual. The renderer's half is an ink swap, never a second draw |
| 422 `RRSC_NMARK` | db marks, 0..4 |
| 424 `RRSC_MARK` | 4 x `RRSM_SIZE` (10): dw `RRSM_X0`, `Y0` (the head), dw `X1`, `Y1` (a missile's tail two ticks back; a flare's point again), view pixels; db `RRSM_KIND` (`RRMK_MSL` 1, `RRMK_FLARE` 2, `RRMK_ENEMY` 80h), db `RRSM_INK` |

`RRSC_XEND` is 464 (`rrrender.pack_scene` writes up to it: the scene
dict's `flash`, `marks` and `seq`). The models R3D carries are
`RRMDL_FIGHTER` 0, `GUNSHIP` 1, `RAIDER` 2, `STATION` 3.

### 11.2 Who writes it

- **With `RRSF_EXT` clear** nobody has claimed the packet, and R3D's draw
  verb writes it itself from the tick counter before drawing it (the
  DEMO: a model turning on two axes, its range sweeping 150 m to 2.5 km and
  back, the model changing every 512 ticks).
- **With `RRSF_EXT` set** (FLT, or a host through the debugger) R3D draws the
  packet when `RRSC_SEQ` differs from `RRSC_DRAWN`, and otherwise writes an
  empty dirty list and draws nothing: COMPOSE then stands still, which is how
  a host pins a pose and reads COMPOSE back.

### 11.3 What R3D guarantees

- For the same packet, COMPOSE's pixels and its dirty list are
  **byte-identical** to `rrrender.render(scene, adapter, prev)` on the
  1bpp (Hercules) and 2bpp (CGA) formats. On the planar format the VIEW of
  the page R3D drew - four planes, 32 bytes a row, at `RRG_VXB` of each of
  the view's rows - is byte-identical to `rrrender.planes(render(...))`
  (there is no list: 8.3).
- For a drawn packet R3D first ADVANCES its dust in place
  (`rrrender.advance`: the forward push, the roll, the turn, respawns from
  `RRSC_DSEED`, all integer and R3D's exactly) and writes the new dust and
  seed back into SCENE; `render` is given the advanced packet. A host that
  pins a packet gets the advanced dust back in it. The forward push is
  SHIFTS, not a multiply a particle (`rrrender.dust_shift`: x SAR a, plus
  that SAR 1, by layer, from the top three bits of |move| * LAYK - within
  20% of x * move * LAYK / 65536).
- Every drawn item has an ANALYTIC dirty box, known before its first span:
  a mesh the bounding box of ALL its projected vertices widened by
  `rrrender.BOX_MARGIN` (3) pixels (`rrrender.mesh_box`); a disc its centre
  +- its radii (a sun's twice that, for the flare), widened across by
  `rrrender.DISC_MARGIN` (2).
- **A disc is a polygon** (`rrrender.disc_verts`): a regular N-gon, N 8, 12
  or 16 by its radius in rows (`rrtables.DISC_N`), its vertices a quarter
  turn of `MUL`s (`DISC_SIN8`) mirrored, drawn by the mesh's `polygon()` -
  so R3D draws it with the mesh's cores, a face's speed (a disc row through
  the old span path was ~2,500 cycles, 6.5). Radii are capped at
  `DISC_RMAX` (127) pixels and rows. A planet is HALF LIT
  (`rrrender.draw_planet`): the N-gon cut by a straight terminator through
  its centre at right angles to the night direction - two polygons, the lit
  half and the night half, every pixel drawn once. Each is clamped to the
  view and held in card bytes, in a SLOT: the backdrop, objects 0 and 1
  (packet order). A line's are its PIECES (`rrrender.line_pieces`): its walk
  cut every K = max(16, ceil(n / 8)) steps, each piece the box of its two
  boundary points - a diagonal's box is mostly black, and a shot's moves,
  so a box and its union with last frame's copied several times the bytes
  the line touches. A walk that may leave the view records its boundary
  points as it goes; a line WHOLLY IN THE VIEW (both ends: the walk is
  monotone between them) whose plot is an OR - a lit dot in COMPOSE - or
  a VGA's latch write is walked UNROLLED (R3UX, R3UY: every pixel of a
  byte its own step with its mask an immediate, no test and no count a
  step; x major forward a byte at a time to the end's byte and backward
  from the end to it - Bresenham run backward from the end with err'' =
  e0 - dmaj is exact - y major a column a block) and its boundary points
  are RECKONED (`r3_lapc`: the minor coordinate at step i gains
  floor((i dmin + dmaj - 1 - e0) / dmaj), carried from piece to piece by a
  remainder, one MUL and one DIV a line). Each frame
  blacks out last frame's boxes, pieces and dust bytes (whole words and
  whole bytes: once the erase is done every byte of COMPOSE is black, so
  more is harmless - but R3DP, whose rows are the CARD's, blacks a box to
  the byte: the byte after the view's last is the cockpit's, and a word
  there was a notch in the panel beside a ship leaving the view); the list is `rrrender.dirty_list` - slot by slot, this
  frame's box and last frame's, their union when both exist and touch,
  else both - then `line_dirty` in RRD_LRECT - line by line, this frame's
  pieces, then last frame's but one equal to this frame's at its place,
  and none inside a slot's rectangle - then this frame's dust bytes and
  last frame's.
- The draw order is COMBAT-PLAN 4.10's: dust (a particle inside the
  backdrop's or an object's box is not plotted), the backdrop, the objects
  far to near, the lines. Dust and lines are drawn in the ink's DOT colour
  (`rrtables.DOT_*`).
- The view R3D draws is the `tools/rrtables.py` geometry row of the
  format, and it refuses to draw (no list written) when the geometry
  record's view or stride differ from that row. **VID's `RRG_FX`/`RRG_FY` are
  not used**: the tables' `fx16`/`fy16` are the focal lengths (D3 tunes them
  there).
- **R3D writes its own code.** A face's four ink pattern bytes and the view
  width and stride are patched into the raster cores' immediates through
  DS (and, in R3DP at the mode set, which card's line walks it takes)
  (a table operand instead costs about 15% of the row loop). That is
  correct wherever DS addresses the bytes CS runs - every real-mode
  bracket, which 6.3 asks for - and is the one thing R3D needs of a
  protected-mode bracket beyond the rest of the spine: a DS that is a
  writable alias of its code.

### 11.3.1 Interlaced backdrops (`RRSF_ILACE`)

The owner's graphics option (5.3, `RRO_ILACE`; F1 in flight, 15.7): with
`RRSF_ILACE` in the packet the backdrop's DISCS - a sun's, a planet's two
halves, every nebula blob - are drawn on the EVEN view rows only
(`rrrender.draw_backdrop(..., lace)`: a span on an odd row is not written).
What it saves is real in all three stages:

- **Raster: half the rows.** One on, one off on every format, because that
  is what the cores make free. The 1bpp and 2bpp cores are two rows already
  (row & 1, 6.4): while the backdrop is drawn (`r3_lace`, round
  `r3_bddraw` in `r3_bddrawil`) each core's PHASE-1 entry - its first three bytes, kept in
  `r3_lsv` - is a `JMP` to a skip stub (`.k1`) that steps both edges a row
  and the row offset a stride and goes to phase 0: an odd row costs some 60
  cycles where a drawn one is ~430, and the meshes after it run the cores
  untouched. The planar cores are one row, ending in the `jne .p` back to
  itself that it always had (an EGA's long row: `je` / `jmp .p`); `r3_lace`
  re-aims that jump (`.pj`) at the skip (`.k`, just past the row) and an
  odd row's entry in `r3_cvtt` there too, for the card's two cores, and
  puts both back after the discs - a row with no interlaced backdrop pays
  nothing (it was 13 cycles when the row ended in a jump of its own to be
  re-aimed: 5.4). Two on,
  two off was not taken: every ink's pattern repeats every two rows (6.4),
  so on Hercules it would keep the dither and lose the saving's shape for
  nothing, and on the CGA its even rows are ONE bank (below).
- **Erase: only the rows drawn.** The backdrop's box (slot 0) carries the
  flag into the history (`r3_cur`/`r3_prv` + `R3_IL`; where a page is drawn
  - planar, and R3DH on a lone Hercules - each page's set, 8.3 and 8.4), and
  the erase blacks a box drawn interlaced on its
  even rows (`r3_fillil`: the box from its first even row, its even rows'
  count, through `r3_fillbox` with a row step of two strides, `r3_fst`; a
  box drawn whole takes `r3_fillbox` as it always did, no test inside it). A box drawn whole is erased whole, so
  a toggle between two frames is exact with no full redraw: each box is
  erased as it was drawn.
- **Present: only the rows drawn** (8.2): the list's rectangle for slot 0 is
  interlaced when this frame's box and last frame's both were (a union of
  one of each is copied whole), as `rrrender.lace_box` lists it: its first
  even row and the count, after every other rectangle.

**None of it is in a frame that has no interlaced backdrop** (5.4). The
flag byte, its tests and the interlaced list are the INTERLACE-AWARE code,
reached only through `r3_iltab`'s patches: `r3_draw`'s compare of the
packet's flags fails for a packet with `RRSF_ILACE` and `r3_ilframe`
patches them in (the erase's `r3_fillbd` and `r3_inprvil`, the raster's
`r3_bddrawil`, the list's `r3_pairil` and `r3_pairend`, `r3_lput`'s count
from `r3_nfull`, the histories a word longer); while aware every frame
comes through `r3_ilframe`, which notes whether this frame's box is
interlaced (`r3_ilc`; `r3_bddrawil` gives it to slot 0) and, once no packet
asks and no history - EITHER PAGE's, where a page is drawn (`R3_PG`: R3DP
and R3DH; the parked set, `r3_kprv`, counts) - holds an interlaced box,
patches them out again. A page build's table has `r3_hswap`'s count where
a COMPOSE build's has the list's rows: the two sets trade their flag bytes
only while aware, and when the patches go out both flags are 0, so no
parked box is ever erased as the other kind. `r3_setgeom`, which empties the histories, patches
them out too. A list that ends in interlaced rectangles says so in its
count (`RRDN_ILACE`, 8.2), which is how VID's whole pass never looks for
one.

**A sun is the exception**: its disc is interlaced but its FLARE (two lines)
is drawn whole, through every row, so its box is erased and listed whole -
the saving there is the disc's raster alone, which is small.

**What overlaps the backdrop is unaffected.** The ship, the lines and the
dust are drawn after it on every row and erased by their own boxes, pieces
and bytes; a line's piece inside an interlaced box is not taken as covered
by it, neither at the erase (`r3_inprv`) nor in the list (`r3_lput`,
`rrrender.render`'s `ldirty`). Once the erase is done every byte of COMPOSE
is still black (the backdrop never wrote an odd row), so 11.3's whole-word
erase stays harmless.

Pinned by `tools/rrexact.py`'s 21 `IL` scenes on all three formats and on
the Hercules page (`hercpage`: both pages' views, 8.4) (the
planet under each ship, lines through it, the view's four edges, the big
planet, the nebula with and without a ship, the sun, the areas, the flag
toggled frame to frame and the backdrop gone) - on 1bpp and 2bpp the glass
too, VID's interlaced copy included - and by `rrrender --selfcheck` (8: the
interlaced disc is the whole disc's even rows, its listed box holds every
pixel, a sun's flare and box whole). The cost in code: R3D +687 bytes on
1bpp and 2bpp and +472 on planar over the tree before the options
(the cores' stubs, `r3_lace`, `r3_fillil`, the interlace-aware list beside
the plain one, `r3_iltab` and its patcher); VID +215 (the interlaced pass
and its two row loops, the row table's for a card neither interleave
describes, `vid_over`). With every option off a frame pays nothing for
them (5.4, 6.5).

**VID was at 75.9% of its slot** with this (12,431 of 16,384 bytes; it was
74.5%), **and at 82.6% with a lone Hercules's pages** (8.4: 13,531 bytes - the
flip, the 32KB page copy, a second page's instrument caches, 512 bytes of
bss, and rrvidhud.inc's two-page code, which VP shares): over the 75% line
where section 2 says a module is split. **It is split now** (13: VIDH and
VIDC, the W2 split's shape), each build with one format's art and code.

### 11.3.2 The hit flash and the marks (the extension, `RR_ABI` 7)

The owner's two (COMBAT-PLAN Wave 7): *a hit flashes the enemy at next to
no cost*, and missiles and flares *drawn simply*. `tools/rrrender.py` is
the rule (`draw_mesh(..., flash)`, `MARK_SHAPES`, `mark_shape`,
`mark_box`, `draw_mark`), and `tools/rrexact.py`'s 13 `FX` scenes pin both
on all four paths (`MACHINE ADAPTER fx` runs them alone).

- **The flash is an ink swap at draw time.** An object whose `RRSC_FLASH`
  byte is not 0 has EVERY visible face drawn in `FLASH_INK` - hull, shade
  7: solid white on all three formats - the same polygons, the same
  order, the same rows; never a second draw. R3D does it by patching the
  two instructions that make a face's ink (`mov ah, [rr_shade + bx]`, `mov
  al, [si]`, at `..@r3_fka` and `..@r3_fkb`) into `mov ah, 7` / NOPs and
  `mov al, 0` for that object (`r3_drawfx`) and back after it (the bytes as
  assembled kept at INIT, `r3_fsv`). A flashing face is CHEAPER than a lit
  one: two immediates for two loads, and one ink, so the cores' patterns
  are patched once an object instead of once an ink.
- **A mark is a few pixels in its ink's DOT colour**, after the lines, by
  shape - yours a 2 x 2 block from the head, the enemy's a three-pixel bar
  with a dot under its middle, so the two read apart on Hercules where both
  inks are lit; a missile adds two tail dots toward its tail point (the
  delta clamped to 4 pixels each way, at half and whole); a flare TWINKLES
  between `+` and `x` by `((RRSC_SEQ >> 1) + its index) & 1`. R3D draws a
  mark's spans with the format's line span (`R3_LSPAN`: COMPOSE's, the
  card's, the planar latch path), clamped to the view.
- **A mark is a line's PIECE.** Its pixels' box (px_box-clamped; none off
  the view) is the one piece of the line slot after the lines' (`r3_nln`,
  counted on: twelve slots, `R3_NLE`), so last frame's marks are erased,
  listed and kept per page exactly as lines' pieces are, by the code that
  always ran - no mark-specific erase, list or page history. The lines'
  piece list grew to 136 (`RRD_MAXLRECT`, 8.2: 8 x 8 + 4 a frame, two
  frames).
- **None of it runs in a frame that has neither** (the same discipline as
  5.4's, though neither is an option). `r3_draw` makes ONE test a frame -
  `mov ax, [es:RRSC_FLASH]` / `or ax, [es:RRSC_NMARK]` / `jnz`, the
  extension's two flash bytes and its count in two words - and only a
  frame with a flash or a mark goes to `r3_xtra`, which copies them and
  patches two CALLs: the mesh loop's (`..@r3_mcall`) to `r3_drawfx` when an
  object flashes, the lines' (`..@r3_lcall`) to `r3_lndrawx`, which every
  frame reaches after the meshes, puts both back and draws the marks.
  Measured with the bench (6.5).
- With R3D drawing them, `FL_MKLINES` is 0 in `rrflt.asm` (12.4): a missile
  is a mark alone and a flare no longer a three-pixel bar (`rrsim.py
  frame_publish(..., mklines=False)` is the packet FLT writes now).

### 11.4 Where the tables and models live

In R3D's own image, generated at build time into `build/rrgen/` by
`tools/rrtables.py --emit` and `tools/rrmodel.py build --emit` and never
committed; TABLES and MODELS stay unassigned. R3D is their only reader, and
DS-relative tables keep every hot read free of an override. INIT converts the
model blobs in place into ready indices, once a load.

### 11.5 One source, four builds (the W2 split)

A machine draws one format, so R3D is assembled four times from
`rr3d.asm`, each build carrying ONE format's cores, line walks, spans, inks,
list and by-x tables (`R3_FMT`, the Makefile's `-D`, is its `RRF_*`), and
one target - COMPOSE, or a hidden page (`R3_PG`):

| build | id | file | format | adapter |
|---|---|---|---|---|
| R3D | `RRM_R3D` 3 | `build/rr3dh.bin` | `RRF_1BPP` into COMPOSE | a Hercules beside a colour card |
| R3DC | `RRM_R3DC` 14 | `build/rr3dc.bin` | `RRF_2BPP` | CGA (and an EGA without mode 0Dh) |
| R3DP | `RRM_R3DP` 15 | `build/rr3dp.bin` | `RRF_PLANAR16` | VP's mode 0Dh, a VGA's or an EGA's (`rr3dp.inc`) |
| R3DH | `RRM_R3DH` 16 | `build/rr3dk.bin` | `RRF_1BPP` into the hidden Hercules page (`-DR3_CARD`) | a lone Hercules (8.4) |

R3DH is R3D's source with `R3_HC`: COMPOSE's cores, spans and walks with
the card's row step at the places a row is stepped (`R3HSTEP`, 8.4), and
from `rr3dp.inc` only what every page needs (`R3_PG`: the clear, the history
by page, the frame's start and end, an erase exact to the byte, no list) and
the card's row arithmetic (`r3_hgeom`, `r3_hrow`). R3D's and R3DC's images
are byte for byte what they were before it, but for the ABI byte.

What every build shares (the transform, the polygon set-up, the dust, the
backdrop, the lines' rules, the erase, the tables and the models) is the
same source, `%if`s round what one format alone needs; nothing is copied.
The mode rows name `RRM_R3D`; the door decides which build that is
(`rr_r3id`, read by `rr_mapid` as VID becomes VP): R3DP where it loads VP,
else R3DH where the kernel says `FSXC_PAGE1` (a lone Hercules), else R3D
where it offers `FSXM_HERC` (VID's first choice, `vid_cand`), else R3DC. A build handed another format's geometry draws
nothing (11.3: the geometry row is checked), so the door's choice and VID's
pick must agree, and do while `vid_cand` is the order they both read.

The split was made at 88.5% of the slot (28,992 bytes, past 2's 75% line).
After it (image + bss of W2's 32KB):

| build | image | bss | total | of the slot |
|---|---|---|---|---|
| R3D | 16,712 | 6,059 | 22,771 | 69.5% |
| R3DC | 16,296 | 4,747 | 21,043 | 64.2% |
| R3DP | 17,398 | 5,240 | 22,638 | 69.1% |
| R3DH | 16,653 | 6,545 | 23,198 | 70.8% |

(Wave 7's flash and marks, 11.3.2, as they stand: R3D 17,261 + 6,383 =
72.2%, R3DC 16,845 + 5,071 = 66.9%, R3DP 17,961 + 5,696 = 72.2%, R3DH
17,202 + 7,001 = 73.9% - some 550 bytes of image each, `r3_xtra`,
`r3_drawfx`, `r3_lndrawx`, `r3_mkdraw` and the shapes, and 330-460 of bss,
the four line slots the marks take and the extension's copy.)

(R3DH carries the second page's history - 486 bytes of bss, as R3DP does - and
the card's row arithmetic, and not the dirty list. R3DP grew 14 bytes for
`RRSV_LATCH` and a one-page clear.)

(The interlaced backdrops of 11.3.1 spent 687, 687 and 472 bytes of image
and 34, 34 and 36 of bss - about 2.2% of the slot - 285, 285 and 182 of
them the interlace-aware code kept apart from the plain frame's, 5.4;
R3DH, which keeps no list, 150 of it. The split alone left them at 69.9%, 65.9% and 67.4%; the raster pass of 6.4
spent 1-3%; the polygon discs of 11.3 gave back 8%: 16,786, 16,812 and
17,516 bytes of image before them; the unrolled line walks of 11.3 spent
741, 287 and 889 bytes of image - 15,255, 15,293 and 15,994 before them -
2.3%, 0.9% and 2.7% of the slot.) On the disk the three are some 12KB each packed, so
`REGULUS.O88` went from 44,386 bytes to 66,541 (66,764 with kern_mega's
work, 6.3): 66 of a 360KB disk's 354
clusters, from 44.

Most of what a build carries is shared: the tables (2.9KB; the disc
half-widths went with 11.3's polygon discs), the models (2.4KB) and the
transform. The by-x tables are the
format's view (448 entries on Hercules, 256 on the others), and a pixel's
own bits live in the odd bytes of the kept-bits table (`r3_pix`), so the
dust and the walks read no table of their own.

## 12. The simulation (FLT) and STATE

### 12.1 The input word

`TICK`'s AX. The spine fills it once a frame from `OSAPI_KEY_MAP` through its
table `rr_keys`; `tools/rrsim.py`'s `IN_*` are the same bits.

| bit | `RRIN_*` | key |
|---|---|---|
| 0, 1 | `PITCH_UP`, `PITCH_DN` | Down arrow (the stick pulled back: nose up), Up arrow |
| 2, 3 | `YAW_L`, `YAW_R` | Left, Right arrows |
| 4, 5 | `ROLL_L`, `ROLL_R` | Q, E |
| 6, 7 | `THR_UP`, `THR_DN` | A, Z |
| 8, 9 | `FIRE1`, `FIRE2` | Space: the PRIMARY mount; Ctrl or X: the ALT mount (12.7) |
| 10 | `NEXT` | Tab (no effect with one enemy) |
| 11 | `FLARE` | F: drop a flare (12.7) |

Bits 12-15 are reserved; the simulation masks them off. A recording's input
word is the whole u16, so the .RRC carries the flare key as it is.

### 12.2 The tick is `tools/rrsim.py`

FLT's `TICK` is `rrsim.tick()` step for step, and leaves STATE's simulation
block identical to `rrsim.pack()` after every tick: the CRC-16 checkpoints
of a recording agree. The block's layout, the constants, the range table
and the ship and AI presets are written once, in rrsim.py: `rrsim.py emit`
generates `build/rrgen/rrsim.inc` for the assembler (never committed).
`RR_SIMVER` 7: the ALT mount, ammunition, missiles and flares in the bolt
slots, the beam's targeting area and the enemy's beam fired in its cone
(12.7); one missile's steer a cycle, in two halves; reortho in eleven stages
of at most three multiplies (12.5.2). (6: the player's turn of 12.5.1 - one
turn a tick at most, to a HELD axis, round robin, in half steps owed by the
ship's `turn_rate`. 5:
4 and the size curve's third tuning, merged. 4: the rules of 12.5 - 3: the
enemy's work spread over the three phases of a cycle, a bolt moving on
every other tick, and turns that are three shears on 16 bits - and the
four backdrop directions OUT of the block: they were never turned or read
by a tick, and the backdrops are cosmetic, 12.6. 2: four bolts, the
backdrop directions not turned by the tick, one loop that moves each bolt
and then tests its hit.)

### 12.3 STATE's map (`RRST_*`)

| offset | what |
|---|---|
| 0 `RRST_SIM` | rrsim's state block (287 bytes at `RR_SIMVER` 7; room for 512) |
| 512 `RRST_SCEN` | the scenario INIT sets up: db player ship, db enemy ship (0 fighter, 1 gunship, 2 raider), dw seed, db `RRSNF_SET`, db `RRSN_AREA` (12.6; cosmetic, in no recording). Clear (a zeroed STATE): fighter v fighter, seed 1, the default area. `RRSNF_NEW`: FLT's next TICK sets it up afresh and ticks nothing; `RRSNF_LOAD`: the same, then the block is the one at `RRST_RSTART` (15.3) |
| 520 `RRST_CKTICK`, 522 `RRST_CKCRC`, 524 `RRST_CKN` | the checkpoint: every 256 ticks the sim's tick and rrsim's `checksum()` of the block, and a count. FLT copies the block at the tick and works the CRC out 16 bytes a tick, so the three change 18 ticks later |
| 526 `RRST_FIGHTS` | fights begun since INIT |
| 528 `RRST_RESTART` | ticks until a finished fight restarts (109, ~3 s): the same ships, the generator's next seed |
| 544 `RRST_REC` | the input ring: dw records, db flags (`RRSRF_FULL`, `RRSRF_MID`), db player, db enemy, dw the seed `new_state` was given, dw ticks, dw `RRSR_T0` (the sim's tick at the segment's start), dw `RRSR_NCK` (checkpoints in `RRST_RCK`), then up to 1,024 records of (db hold 1..255, dw input word) from the segment's first tick. `rrsim.py ring DUMP` replays a ring from a fight's start |
| 3648 `RRST_RSTART` | the segment's START STATE: the block at `RRSR_T0` (section 15.4) |
| 4160 `RRST_RCK` | 128 x dw: the CRC of the block after 256 n ticks of the segment, n = 1.. |
| 7168 `RRST_PRIV` | FLT's scratch, to the segment's end |

A host that wants exact ticks sends `RRMB_HOST` 1, pokes `RRST_SCEN`,
reloads FLT (`RRMB_LOAD` `RRM_FLT`: INIT sets the scenario up) and steps
with `RRMB_STEP`, reading the block between steps.

### 12.4 What FRAME publishes

Every frame: `RRSF_EXT` set, `RRSC_SEQ` bumped, the light, the AREA's
backdrop (12.6: `RRSC_BD`, or a station as the object after the enemy), the
dust's motion, and the INSTRUMENT block (13.1). Object 0 is the enemy (none
once it is destroyed or has jumped out): its model, a level of detail by
range (near below `FL_LOD0` = 2,000 hu, which is 1 km; mid below 8,000), its
centre `(x, -y, z)` and basis `(X.x, -X.y, X.z)`, `-(Y.x, -Y.y, Y.z)`,
`(Z.x, -Z.y, Z.z)` - the simulation's frame is y UP and view space and a
compiled model's frame are y DOWN - and the range.

**The options** (5.3), applied by `fl_optap` at INIT and at `RRV_W1_OPTS`
(5.4) - FRAME reads none: `RRSC_FLAGS` is `RRSF_EXT`, with `RRSF_ILACE` when
`RRO_ILACE` is set (11.3.1), an immediate of FRAME's own that `fl_optap`
writes; `RRSC_NDUST` likewise.

**The dust.** `RRSC_NDUST` is 16, or 12 when `RRO_DUST` is set (`FL_NDUST`,
`FL_NDUST12`: the packet's first 12 of R3D's particles; the other four keep
their places in SCENE and come back where they were), and each packet carries what the ticks
since the last one did: `RRSC_MOVE` = the sum of `pspeed` over those ticks
>> 8 (half-metres), and `RRSC_YAW`, `RRSC_PITCH`, `RRSC_ROLL` = the turns
the player made, each `10430 >> k` for the shift `k` that turn used
(`turn_k` for a whole step, `turn_k + 1` for a half, 12.5.1: a radian in
1/65536 turn, shifted like the turn itself), positive for nose right, nose up and right wing down.
The tick accumulates them in FLT's scratch (`SC_dmov`, `SC_dyaw`, ...),
OUTSIDE the simulation block and its CRC; FRAME publishes and clears them,
and leaves `RRSC_DUST` and `RRSC_DSEED` alone.

**The lines** (at most `RRSC_MAXLINE`), projected with VID's focal lengths:
the crosshair (two, at the view's centre, ink hull 7); each live bolt inside
the view from its head to where it was two ticks before; and the beams fired
since the last packet (the tick ORs its events into `SC_fev`) - the
player's as two lines from the lower edge at a quarter and three quarters of
the view to the enemy when the beam LOCKED (`EV_P_BEAM_HIT`) and the enemy
is on the view, else to the crosshair: the true aim line is the nose, whose
far end is the view's centre, so a miss converges beside the ship and is
seen to miss; the enemy's (when it is on the view) from itself to the lower
edge's centre when it hit, else along its own nose `Z`: 4,096 hu, or to the
plane z = 16 when it comes at the viewer, projected (saturated at eight
focal lengths) and clipped to the view - it passes the cockpit by
(`rrsim.frame_ebeam`, `fl_ebeam`). Up to `RR_SIMVER` 6 every beam ended on
the enemy or on the cockpit's centre, hit or miss. A line is drawn in its
ink's DOT colour, and red's on CGA is colour 2, the wings' magenta, so shots
take inks whose dot is white on CGA and lit on Hercules: `beam` shade 0 for
the player's (cyan on a 16-colour card), `glow` shade 0 for the enemy's
(orange). The player's bolts leave the origin along the view axis, which
projects onto the crosshair, so FRAME draws them from a gun mount (24 hu to
a side by slot, 16 below the eye; cosmetic), and a tail still behind the
glass runs down the ray from the crosshair through the head to the lower
edge - a converging tracer.

**`RR_SIMVER` 7: the rest of the packet** (`rrsim.py frame_publish` is the
rule, word for word, and `FrameState` what FLT keeps between FRAMEs): a
missile is a MARK and a flare a mark at its point (`sun` shade 7), and R3D
draws them (11.3.2) - `FL_MKLINES` is 0 in `rrflt.asm`, `frame_publish`'s
`mklines=False`. (With 1 a missile was also drawn as a bolt's line and a
flare as a three-pixel bar: the stand-in until R3D drew the marks.) `RRSC_FLASH` (11.1): object 0 flashes
`FL_FLASHN` frames after a hit on it (`EV_E_SHIELD` or `EV_E_HULL` since
the last packet), counting down a frame. The cockpit's extras are the RRSX
block (13.1.1). Measured exact against the rule on MartyPC, CGA and
Hercules, bot-driven fights of every kind in lockstep: the block, the lines,
the marks, the flash and RRSX equal after every FRAME.

### 12.5 What a tick costs, and the rules that buy it

The tick runs about 2.4 times a displayed frame, and a frame has some
318,000 cycles of a 4.77 MHz 8088 for everything, so the budget is a
typical tick of 7,000 cycles, a turning one of 9,000 and a worst one of
13,000. MartyPC's cycle counter, fighter v gunship seed 5 driven by the host
(the median and 95th percentile over every tick of the run):

| | `RR_SIMVER` 2 | 3 |
|---|---|---|
| no input | 9,954 (p95 21,220) | 6,521 (p95 9,350) |
| pitch held | 13,745 (20,946) | 6,945 (10,875) |
| all three axes held | 18,922 (27,659) | 9,767 (12,618) |
| three axes and both mounts | 20,748 (30,026) | 10,807 (14,251) |
| a bot's fight, seed 7 | 13,805 (21,860) | 7,533 (10,998) |
| the worst tick seen | 53,737 (the checkpoint CRC) | 17,817 |

The scenario keeps four of the gunship's bolts in the air most of the time,
so it is near the worst a bolt can cost; in the bots' fights one or two are
live. The turning and worst rows are still over budget by some 8%: what is
left is the player's turn (four rotations and two a live bolt) and a hit
test that runs its four samples.

`RR_SIMVER` 3 changed these rules for it, each checked against `rrsim.py
sweep` (fight lengths, results, the fight band, bumps, the AI states) so
that fights keep their character and a passive player still loses:

- **Turns are three shears, with no fourth term** (`rot3`), and a bolt's
  velocity turns by two (`rot2`). The 48-tick re-orthonormalisation absorbs
  the basis's slow drift.
- **The enemy's position turns on its integer words**, as a bolt's does;
  the fence that keeps those words inside s16 is the range (`FENCE`, 29,000
  by `rlen`), one compare instead of three.
- **The enemy's work is spread over the cycle**: phase 0 turns its pitch,
  works out its velocity `E` for the cycle and fires; phase 1 turns its yaw
  and takes its view of the player, `T`, into the block; phase 2 decides,
  steering by `T`, and runs the timers and the re-orthonormalisation (now
  five stages of at most six multiplies; eleven of three since `RR_SIMVER` 7, 12.5.2). `E` is not turned by a player turn
  in between.
- **The enemy steers and aims its cone at the player itself**, not at a
  lead point in its own frame (four multiplies a decision); its turrets
  still lead their shot.
- **A bolt moves on every other tick** (bolts 0 and 2 on even ticks, 1 and
  3 on odd), two ticks' worth, testing its hit over the two-tick step, and
  **lives until a little past the range it was fired at** (`(range >> 5) +
  BOLT_SPARE`, never past the weapon's life).
- **The enemy's cooldowns, `hit_age` and `bump_cool` count on phase 2 by
  3**; the player's cooldowns still count every tick.

What FLT adds without changing a rule: every turn is inline code with its
addresses as immediates, one copy per pair of components; an aim with no
free bolt is not worked out; a bolt whose four samples are all past the hit
radius on one axis is ruled out without them; the checkpoint CRC is spread
over 18 ticks (12.3).

### 12.5.1 The player's turn (`RR_SIMVER` 6)

The owner's report: holding a turn, the dust "jumps, jumps, pauses,
jumps". Up to `RR_SIMVER` 5 an axis turned only on its own phase - pitch on
phase 0, yaw on 1, roll on 2 - in whole steps (`2^-turn_k` rad), so a held
axis turned on a third of the ticks, and a frame of two or three ticks held
one step or none: measured on CGA at 15.2 frames a second (the real 2-3
tick mix), a held yaw published 2,2,2,2,0 half steps frame after frame, a
zero every fifth frame.

The rule now (rrsim.py's header and `turn_rule()` are the authority):

- An axis is HELD when exactly one of its two bits is; `n` axes are held.
  With none, `tacc` = 0.
- The ship OWES `n x turn_rate / 256` half steps a tick: `owed = tacc + n
  x turn_rate`; it PAYS `min(owed >> 8, 2)` - one half step (shift
  `turn_k + 1`) or, with two owed, one whole step (shift `turn_k`) - and
  keeps `tacc = min(owed - pay x 256, 255)`.
- A paid turn goes to the first held axis at or after `tnext`, and `tnext`
  becomes the axis after it: a round robin among the held axes.

So there is still at most ONE player turn a tick - the worst case (all
three held) is the turn every tick it always was - and the enemy's phase
spread is untouched. A single held axis turns in half steps on two ticks
of three (the fighter, the gunship) or one of two (the raider), evenly
spread; two held axes owe 4/3 half steps a tick between them (the raider
1) and are paid in half and whole steps alternately; three are paid whole
steps every tick (the raider 1.5 half steps). Every held axis turns at the
ship's rate however many are held, as before. `turn_rate` is 64/3 x the
bits the old duty had set: the same rate.

| ship (player) | `turn_k` | was: duty | deg/s per axis | now: `turn_rate` | deg/s per axis |
|---|---|---|---|---|---|
| fighter | 4 | `FFh` | 43.45 | 171 | 43.54 |
| gunship | 5 | `FFh` | 21.73 | 171 | 21.77 |
| raider | 4 | `EEh` | 32.59 | 128 | 32.59 |

`turn_duty` is the ENEMY's rule only (a player preset leaves it 0); an
enemy preset carries the `turn_rate` its duty equals (128, 107, 107) for
SHL's bar. The two state bytes are the old spares: `tnext` at 15, `tacc` at
27; `turn_rate` is the stat block's last byte.

Measured on MartyPC (os8088_5150_cga_gla, fighter v gunship, the 6.5 bench
host-stepping 2-3 ticks a frame as the game's 15.2 frames a second do, a
held yaw, 120 frames; half steps a frame):

| | frames of 0 / 1 / 2 / 3 half steps | per tick of the frame: mean, spread |
|---|---|---|
| `RR_SIMVER` 5 | 24 / 0 / 96 / 0 (2,2,2,2,0 ...) | 0.668, 55% |
| `RR_SIMVER` 6 | 0 / 48 / 71 / 1 (2,2,1,2,1 ...) | 0.669, 28% |

Pitch and yaw held together: no zero frames on either axis (before: one in
five on each), spread 34-39% (55%). What it costs, the 6.5 bench on CGA
with the EMPTY area, two ticks a frame (thousands of cycles a frame, mean /
worst tenth):

| input | 2 ticks: before | after | a frame: before | after |
|---|---|---|---|---|
| yaw held, both mounts | 14.4 | 17.5 | 312.4 / 380.2 | 315.4 / 386.7 |
| three axes, both mounts | 18.9 | 19.6 | 321.9 / 383.4 | 322.5 / 385.7 |
| the bad scene's input (6.5) | 16.2 | 19.2 | 318.7 / 382.9 | 320.2 / 388.3 |

A single held axis now turns on twice as many ticks (+1.6k cycles a tick
while it is held: the turns themselves, inherent in turning more often);
the rule's own code is ~370 cycles a tick with any axis held (three axes,
which turned every tick before too: +0.7k a frame). About 1% of a frame at
the mean, under 2% in the worst tenth. `rrsim.py ops`' worst-case tick
estimate: 12,928 -> 13,288.

### 12.5.2 `RR_SIMVER` 7's cost

What Wave 7 adds to a tick: the ALT mount's and the flare key's tests, the
second event word, the player's seeker (a cone test on phase 2), the
missile's steer (one a cycle: an aim of a DIV on phase 0, a turn of three
multiplies on phase 1), a slot's kind tests, and on phase 2 the enemy's
seeker and flare. To pay for it, the rules moved:

- **reortho in eleven stages of at most three multiplies** (12.2; five of six
  before), carrying a dot product or a norm in `rtmp`; the whole set every
  16 cycles still. The world's orientation `SC_W` (12.6) follows: a stage
  every fourth FRAME, (count >> 2) & 15 < 11, its carry beside it (`SC_wrt`).
- **the steer in two halves** on phases 0 and 1, never on phase 2 (where
  the enemy decides, seeks and flares), one missile a cycle;
- **the player's seeker on phase 2 by 3**, the enemy's beside it;
- `rrsim.py ops` no longer bills three multiplies to step 8's motion: they
  moved to phase 0's `E` in `RR_SIMVER` 3 and the model kept both (-540 a
  tick, a model correction, not a saving on the guest).

`rrsim.py ops`, the worst case (all three axes turning, both mounts and the
flare key held, the enemy turning and deciding, four live slots):

| four live slots | `RR_SIMVER` 6 | 7 |
|---|---|---|
| four bolts (the old worst case) | 13,288 (phase 0) | **12,932** (phase 0) |
| two bolts, two missiles | - | 14,492 (phase 2: an enemy flare, its decoy draws and a bolt replaced, beside the seekers) |
| four missiles | - | 14,492 (phase 1: a steer's turn beside the view) |

So the old worst case is back under the 13,000 budget, and a tick with
missiles in the air and a flare dropped is some 11% over it. The ticks
that carry missiles are few (two to four rounds a side a fight).

MartyPC, the 6.5 bench on CGA, the EMPTY area, two ticks a frame, 237
frames (thousands of cycles; the bench's input holds the ALT key on half
the frames, which fires the fighter's missiles now and fired its bolt
before):

| | `RR_SIMVER` 6 | 7 |
|---|---|---|
| 2 sim ticks, mean / worst tenth | 19.1 / 19.7 | 20.0 / 21.2 |
| W1.FRAME | 7.7 / 10.0 | 9.3 / 13.0 |
| a frame | 321.3 / 381.3 | 321.2 / 384.7 |

The cost is the missiles': over the first 80 frames, while the three the
fighter launches are in the air, the two ticks cost 2.9k to 4.4k more and
FRAME 1.2k to 5.8k more (a missile is a line AND a mark); after them the two
ticks cost 0.3k to 1.4k LESS than `RR_SIMVER` 6's (the reortho split, no
bolt in the air). Before the terminal rule (12.7) the bench's missiles
orbited its pinned target for 280 ticks and the two ticks cost 22.4k.

### 12.6 Areas and their backdrops

An AREA (COMBAT-PLAN 4.11) holds up to four backdrops at fixed directions on
the sky. They are COSMETIC: nothing in the simulation reads them, so they
are not in the block (`RR_SIMVER` 4) and no recording carries the area
(`RRSN_AREA` is the scenario's, 12.3). `tools/rrsim.py`'s `AREAS`,
`Orient` and `area_packet` are the rule, word for word, and `rrsim.py emit`
writes FLT's table (`fa_tab`, `fa_neb`) and SHL's names (`fa_names`).

- **The orientation.** FLT keeps, OUTSIDE the block (its scratch), `SC_W`:
  the world's x, y and z axes in the player's frame, s2.14. It is the
  identity at every setup, and every player turn turns it exactly as it
  turns the enemy's X, Y and Z (`FL_TURN`'s last loop: three `rot3`s).
  Every fourth FRAME runs one stage of the enemy's re-orthonormalisation on
  it (`fl_reortho`, W swapped into X, Y, Z for the call): the whole set
  every 64 frames (`RR_SIMVER` 7: eleven stages, the carry `SC_wrt`; 32 before).
- **An item** is a kind (sun, planet, nebula, station), an AXIS of the
  world (+x, -x, +y, -y, +z, -z) optionally tilted toward a second axis by a
  shift, a radius (tangent 4.12) and inks. Its direction is a column of W
  plus a shifted column: **no multiply places a backdrop**.
- **FRAME's pick**: the item with the greatest view z; published when that
  z is at least `FA_ZMIN` (10,240, some 51 degrees off the nose), else
  nothing. A sun or a planet is one blob; a planet's night direction is
  away from the area's light axis (`-L.x`, `L.y`, `SAR 7`); a nebula is its
  template's four blobs, each the item's direction plus shifted multiples of
  the two other axes (shifted once a frame); a STATION is an object after
  the enemy (the station model at its level, the world's axes as its basis,
  its range word setting the scale, `0FFFFh` the floor size), and with no
  enemy object 0 holds the place (model `0FFh`, z 0, so SND locks on
  nothing).
- **The rule that only one is ever in view** (`rrsim.area_check`, run at
  emit): every pair of an area's items is further apart than twice the
  widest view's circumscribed half-angle (37.9 degrees, CGA's) plus both
  angular radii (a sun's flare doubles its own; a nebula's is its blobs'
  spread; a station's is taken as 6 degrees). It is why a planet's radius
  is 520 (7.2 degrees) and a sun's 170.
- **The areas**: SHL offers the first five - `EMPTY`, `PLANET` (a planet
  and its sun), `STATION` (a station and a planet), `SUN+NEB`, `SYSTEM`
  (all four kinds; the default, and a zeroed STATE's) - and four more exist
  for the frame benchmark (6.5): one kind on the four horizon axes, so one
  is in view most of the time while the player yaws (they break the rule
  above on purpose and are not offered).

What FRAME's part costs, measured (6.5): W1.FRAME rose from 7,700 cycles a
frame (EMPTY) to some 10,800 (a sun or planet), 11,700 (a station) and
17,300 (a nebula).

### 12.7 Weapons, ammunition, missiles and flares (`RR_SIMVER` 7)

The owner's Wave 7 (COMBAT-PLAN 10): a beam that misses is SEEN to miss, a
primary and an ALT weapon on every ship, a tracking missile, flares.
`tools/rrsim.py`'s header is the rule word for word; this is its summary.

**Mounts.** A ship's `w[0]` is its PRIMARY (Space, `IN_FIRE1`), `w[1]` its
ALT (Ctrl or X, `IN_FIRE2`). A mount whose preset `ammo` is 0 draws on the
ship's ENERGY (the one pool, `energy` a shot); one whose `ammo` is not 0
starts a fight with that many ROUNDS (`pammo[n]`, `eammo[n]`, in the block)
and spends one a shot, refusing at 0 (`EV2_DRY`). A missile sits on the alt
mount only (`rrsim.py emit` asserts it).

**The beam's TARGETING AREA.** A beam LOCKS - and a lock is a hit - when the
target's centre is within its apparent radius PLUS the weapon's `area` of
the aim axis, in normalised view units (u = x / z x 1024; the view's
half-height is 512): `d x 1024 <= (((A(r) x hit_radius) SAR 5) + area) x z`.
The area JOINS the ship's own size (an upgrade that widens it is one byte of
the weapon record); 0 is the old rule, the crosshair on the ship's disc. A
lock is drawn to the ship, a miss along the true aim line (12.4). The
player's beam fires on its key whatever it aims at; the ENEMY's now fires
when the player is inside its profile's cone (`fire_tol`, the bolt's) and
hits only inside its lock, so it too misses (up to `RR_SIMVER` 6 it fired
only on a hit).

**The LOCK.** The player's seeker, on phase 2, counts `plock` up by 3 to
`LOCK_T` (18: six cycles, half a second) while the enemy - as step 9 saw it
- is inside the alt missile's cone (`max(|x|, |y|) < z SAR lead`, `lead` 3:
about 7 degrees), inside its `range` and while a round is left; anywhere
else `plock` is 0 (`EV2_LOCK` on the tick it locks). On phase 2 because a
test every tick cost a third of a cone test a tick for nothing a player can
feel (12.5.2). Chosen over "instant inside the
targeting area" because a lock that takes holding is a skill and a thing a
cockpit can show (RRSX's lock and count), and it costs one cone test a tick.
The enemy's `elock` is the same test on T, on phase 2, counting by 3
(`EV2_ELOCK`).

**The MISSILE.** The alt key with the lock: a missile at the origin flying
the nose at `(speed << 8) + pspeed`, a round spent, `plock` 0 (no lock:
`EV2_NOLOCK`, nothing spent). The enemy's: in a FIRING state on phase 0,
mount 0 not having fired, `elock` = `LOCK_T`, then ONE DRAW below the
profile's `msl_ch` (sparing: 24, 40, 16 of 256 a decision), flying at the
player itself (the turret's aim without a lead). In flight it moves as a
bolt and steers: ONE missile a cycle, in two halves - on phase 0 the first
live missile at or after `mnext` (a round robin) takes its AIM, `aux` = q =
`(speed << 14) DIV rlen(D)` for D its target less its position; on phase 1
that slot TURNS: `vel[c] += clamp((D[c] x q) SAR 6 - vel[c], +-((speed <<
8) SAR MSL_TURN))` - pure pursuit, its turn limited per axis (one missile
in the air steers every 3 ticks, two every 6) - and TERMINAL, unlimited
(`+-(speed << 8)`, a full re-aim) once `q >= MSL_QTERM` (1,024: the target
within `speed x 16` hu), so a missile that overshoots a slow target turns
back onto it rather than orbiting it at its turning circle (it did, on the
6.5 bench's pinned target, until this rule). Its target is the opponent,
or a flare (below). Its hit is a bolt's test with `MSL_FUSE` (24 hu) for
the bolt's 16, `dmg` to shields then hull (`EV2_MSL_E`, `EV2_MSL_P`); its
life out, `EV2_FIZZLE`. An enemy missile chasing the player within
`MSL_NEAR` on every axis after its move: `EV2_NEAR`.

**FLARES.** F with a flare left and `pfcool` 0: a flare at the origin with
velocity 0 - it stays where it was dropped in the world, so the ship flies
on from it - life `FLARE_LIFE`, `pfcool` = `FLARE_COOL`. The enemy drops one
on phase 2 (after its seeker, unless frozen) when it has one, `efcool` is 0
and a player missile chasing it is within `FLARE_R` of it on every axis. A
dropped flare DECOYS: every live missile chasing the dropper, slot 0..3 in
order, takes ONE DRAW; under `DECOY_CH` it chases the flare from then on (its
flags' bits 3-5), spends itself on it within `FLARE_FUSE` (`EV2_FIZZLE`) or,
the flare gone, flies straight.

**The slots.** Missiles and flares live in the four bolt slots (`flags`:
bit 0 the owner, bit 1 a missile, bit 2 a flare, bit 3 decoyed, bits 4-5
the flare's slot; `aux` the steer's q), so a player turn costs what four
live bolts always did. A missile or a flare with no free slot takes the
BOLT slot with the least life (the first of equals; never a missile's or a
flare's); with none it is not launched and nothing is spent.

**The second event word** `events2` (`EV2_*`): `P_MSL`, `E_MSL`,
`P_FLARE`, `E_FLARE`, `MSL_E`, `MSL_P`, `DECOY`, `FIZZLE`, `LOCK`, `ELOCK`,
`NEAR`, `NOLOCK`, `DRY` - in the block, and ORed between FRAMEs into RRSX.

**The numbers** - ONE table, `rrsim.py`'s weapons table, first numbers and
not a balance pass:

| | player | enemy |
|---|---|---|
| beam `area` | 16 (two CGA pixels) | 24 |
| missile: dmg, cool, range, speed, life, cone, rounds | 40, 36 ticks, 4,096 hu, 24 hu/tick, 200 ticks, `lead` 3, 3 (the gunship 4) | 32, 120 ticks, 4,096 hu, 22 hu/tick, 200 ticks, `lead` 3, 2 |
| who carries one | fighter, gunship (the gunship's beam is gone) | fighter, gunship |
| the raider's alt | its bolt gun, on energy | the same |
| flares | fighter 3, gunship 4, raider 5 | 2, 3, 3 |
| `msl_ch` (/256 a decision, locked) | - | fighter 24, gunship 40, raider 16 |
| `LOCK_T` 18, `MSL_TURN` 2, `MSL_QTERM` 1,024, `MSL_FUSE` 24, `MSL_NEAR` 1,536, `FLARE_LIFE` 72, `FLARE_COOL` 18, `FLARE_FUSE` 32, `FLARE_R` 1,280, `DECOY_CH` 160 | | |

What it did to the fights (`rrsim.py sweep`, 8 seeds, the bot now using the
alt mount and flares): every pairing ends as it did (the passive player
still loses every fight; the raider still escapes the fighter and the
raider), the fighter's fights run longer (its bolt became three missiles:
fighter v fighter 40 s -> 67 s, v gunship 33 s -> 80 s), the raider's are as
they were.

## 13. The cockpit and its instruments (VID)

The 3D view is a rectangle of the screen (8.1); the rest is the cockpit: a
canopy frame round the view with struts, side consoles, and a console below
it. It is mostly static ART put on the card once at the mode set, and
INSTRUMENTS that redraw only when what they show changes. VID draws it on
Hercules and CGA, VP in mode 0Dh (8.3) - the same instruments, the same
source (`rrvidhud.inc`, assembled into both with `VID_P16` for VP).

**VID is two builds of `rrvid.asm`** (Wave 7; the W2 split's shape, 11.5),
because a machine draws one format: **VIDH** (`RRM_VID`, `build/rrvid.bin`:
Hercules, its two pages on a lone card, 8.4) and **VIDC** (`RRM_VIDC` 17,
`build/rrvidc.bin`, `-DVIDB_CGA`: the CGA's 320x200), each with ONE
format's art, layout, row loops, text and present (`%ifdef VIDB_HERC` /
`VIDB_CGA`; `rrpanel.inc` emits `rp_herc` or `rp_cga` by the same define).
The door picks slot V's occupant in `rr_mapid` - VP on a VGA or an EGA
with mode 0Dh, VIDC where the CGA's R3DC draws (`rr_r3id`), else VIDH - and
`rr_mine` holds VID, VIDC and VP as one alternate set, so the module cache
holds the one this machine loads (7.4). The split took VID from 9,485
bytes of image to 7,990 (VIDH) and 5,153 (VIDC) before Wave 7's cockpit
was added to them (13.6).

### 13.1 The INSTRUMENT block (`RRSI_*`, at `RRSI` = 512 of SCENE)

The simulation's FRAME copies its values here, RAW: no pixels, no strings,
no scaling. VID owns every decision about how a value looks. A zeroed block
(`RRSIF_LIVE` clear: no FLT) shows empty bars and no target.

| offset | field |
|---|---|
| 0 `RRSI_FLAGS` | db `RRSIF_LIVE` 1: a producer wrote it |
| 1 `RRSI_RESULT` | db rrsim's `RES_*`: 0 fighting, 1 won, 2 lost, 3 the enemy escaped, 4 the player did |
| 2 `RRSI_MODEL` | db the enemy's `RRMDL_*` |
| 3 `RRSI_AI` | db the enemy's AI state (rrsim `AI_*`; 5 is FLEE) |
| 4 `RRSI_SPEED` | dw the player's speed (signed), dw its maximum |
| 8 `RRSI_ENERGY`, 12 `RRSI_SHIELD`, 16 `RRSI_HULL` | the player's: dw value, dw maximum |
| 20 `RRSI_ESHIELD`, 24 `RRSI_EHULL` | the enemy's: dw value, dw maximum |
| 28 `RRSI_RANGE` | dw the TRUE range, half-metres (u16) |
| 30 `RRSI_POS` | 3 x dw the enemy from the player, the sim's frame (x right, y UP, z forward), half-metres |
| 36 `RRSI_FAR` | dw rrsim's `far_timer` |
| 38 `RRSI_EVENTS` | dw the last tick's `EV_*` word |

`RRSI_SIZE` is 40. FLT writes it at the end of its FRAME, a list of copies
(`fl_frame`, `FL_I`), and nothing else depends on it.

What VID derives from it: there is a TARGET unless the result is 1 or 3. The
message line shows, in this priority: the result (TARGET DESTROYED, SHIP
DESTROYED, TARGET JUMPED OUT, CONTACT BROKEN), HULL CRITICAL (hull under a
quarter), SHIELDS DOWN, ENERGY LOW (under an eighth), TARGET SHIELDS DOWN,
TARGET RUNNING (AI FLEE), CONTACT FADING (`RRSI_FAR` > 0), or nothing.

### 13.1.1 The combat extras (`RRSX_*`, at `RRSX` = 574 of SCENE, `RR_ABI` 7)

After the NOTE, so VID's copy of the block and the note is unchanged: FLT's
FRAME writes it, RAW, for what the cockpit will show - the ammunition
readout, the lock, the player's hit flash, the portraits and the taunts
(13.3, 13.5 draw them).

| offset | field |
|---|---|
| 0 `RRSX_FLAGS` | db `RRSIF_LIVE` |
| 1 `RRSX_LOCK` | db the player's missile lock: 0 none, 1 locking, 2 locked |
| 2 `RRSX_PAMMO` | db x 2: the player's rounds by mount (0 the primary, 1 the alt); 0FFh: the mount draws on energy |
| 4 `RRSX_PFLARE`, 5 `RRSX_EFLARE` | db the player's flares, the enemy's |
| 6 `RRSX_EAMMO` | db x 2: the enemy's rounds, as `RRSX_PAMMO` |
| 8 `RRSX_FEV`, 10 `RRSX_FEV2` | dw rrsim `EV_*` and `EV2_*` of every tick since the last packet, ORed - a one-tick event (a launch, a lock, a decoy) is never lost between frames |
| 12 `RRSX_COMM`, 13 `RRSX_COMMN` | db the last COMM (`RRCM_*`), db its serial, bumped with every new one |
| 14 `RRSX_PFLASH` | db frames left to flash the cockpit: the player was hit (`EV_P_SHIELD` or `EV_P_HULL`), `FL_FLASHN` frames - the player's flash is the cockpit's, not the view's |
| 15 `RRSX_WARN` | db `RRSXW_MSL` 1: an enemy missile is chasing you; `RRSXW_LOCK` 2: the enemy has locked on you |
| 16 `RRSX_PLOCK`, 17 `RRSX_LOCKT` | db the lock's count and `LOCK_T`: a progress bar |

`RRSX_SIZE` is 18, and VID's copy of the block (13.3) takes it: the
readout, the HIT lamp, the warning and the lock read it there, the faces and
the comms in SCENE itself (13.5). **A COMM** is a taunt's trigger, not its text: FRAME
publishes the first of these that happened since the last packet, in this
order - `RRCM_DEATH` 1 (your ship destroyed), `KILL` 2 (the enemy), `E_JUMP`
3 (it jumped out), `MSL_IN` 4 (it launched a missile at you), `E_FLEE` 5
(it broke off), `P_SHDOWN` 6 (your shields went down), `E_SHDOWN` 7 (its),
`P_HURT` 8 (you took a hull hit or a missile), `E_HURT` 9 (it did),
`DECOY` 10 (a flare took a missile). Who says what, and how often, is the
taunt's agent's.

### 13.2 The art: source, conversion, asset

`tools/rrpanel.py` is the art. Each layout (HERC 720x348; LO 320x200 for CGA
and mode 0Dh) is a short list of drawing calls - rectangles, bevels,
polygons, lines, ellipses - in MATERIALS. A material names a Regulus-16 ROLE
(the colour truth, `tools/rrtables.py`), a HERCULES pattern chosen by hand
(the monochrome face is designed, not a dither of the colour) and optionally
a CGA pin (two colours and a level); otherwise CGA takes rrtables' role
reduction, the one the inks use. Mode 0Dh's asset is the role itself.

`rrpanel.py --emit` writes `build/rrgen/rrpanel.inc` (never committed): per
format a header (`RPH_*`), the instrument records (`RPI_*`, 12 bytes), the
static labels, the bar patterns, the text colour combinations, the
scanner's two dot sprites, and the art STREAM; and
the planar format's records and art: four plane streams, each
expanded with the map mask and read map select on its plane, so UP and ROW
read the plane they write. The instruments' resting state (empty bars on their tracks,
blank fields, no dot) is part of the art, so VID's caches start true.
`--png` writes previews with sample values; `--selfcheck` decodes every
stream again.

The stream is expanded straight onto the card at the mode set, in screen
row order (`vid_art`); no op crosses a row's end, and the 3D view is always
skipped:

| op | bytes | meaning |
|---|---|---|
| LIT | `00nnnnnn` + n+1 bytes | literal bytes |
| FILL | `01nnnnnn` b | n+1 copies of b |
| SKIP | `10nnnnnn` | n+1 bytes left as the mode set cleared them |
| UP | `11nnnnnn` r (n+1 <= 63) | n+1 bytes copied from the same columns r rows up |
| ROW | `FF` r | at a row's start: the whole row is the row r up |

The assets ride INSIDE the module's image (VIDH: Hercules' 3,330 bytes,
VIDC: the CGA's 1,064; VP: mode 0Dh's four planes, 2,764), so a real-mode
bracket on kern_mega needs no file read to draw them (6.3). The PORTRAITS do
not: they are data, in `REGULUS.ART` (13.5).

**Wave 7's layout** (both layouts, the owner's approved mock-ups): a
PORTRAIT above each side's pair of gauges in a well with a frame round it -
24 x 28 at (4, 22) and (292, 22) on 320x200, the gauges 65 rows where they
were 97; 48 x 44 at (48, 120) and (624, 120) on Hercules, the gauges 53 rows
where they were 101 (`PORTRAIT_AT`; `tools/rrface.py`'s assets are shifted
to those byte phases) - the OWN side's HIT lamp a 2-row strip under its
portrait, and the READOUT where the target block's warning stripes were
(13.3). The header grew `RPH_NURG`, the portraits' places (`RPH_PX0` ..
`RPH_PY1`) and `RPH_SFONT` (40 bytes).

### 13.3 The instruments and the HUD verb

| kind | draws |
|---|---|
| `IT_HBAR` | a horizontal bar: length = value x len / maximum, the FILL pattern left of it, the TRACK right |
| `IT_VBAR` | a vertical gauge filling from the bottom: byte aligned on VID; on VP a span a row like a bar's, its width in pixels (`RPI_AUX`) |
| `IT_TEXT` | a field: `TS_RANGE` ("1.23KM" below 10 km, "12.3KM" above), `TS_NAME`, `TS_MSG` (centred, 20 cells), `TS_FPS` ("nn.n", frames in the last 73 ticks x 5) |
| `IT_SCAN` | the scanner: the enemy's unit direction (x, y) scaled to the disc, Elite's compass; a solid dot ahead, a ring behind |

Wave 7's instruments (`tools/rrpanel.py`):

| instrument | kind | shows |
|---|---|---|
| the HIT lamp | `IT_HBAR` of `RP_DV` (a word VID derives: `RRSX_PFLASH` not 0, of 1), `lampon` / `lampoff` | the player was hit: lit for FLT's `FL_FLASHN` frames - the player's flash is the cockpit's (13.1.1), never the view's |
| `TS_WARN` | text, 4 cells | `MSL!` an enemy missile on you (`RRSXW_MSL`), else `LKD!` the enemy's seeker locked on you (`RRSXW_LOCK`), else blank |
| `TS_LOCK` | text, 4 cells | your missile lock: blank, `LOCK` locked, and while locking its letters lit as the count rises - `L...`, `LO..`, `LOC.` (`RRSX_PLOCK` x 4 / `RRSX_LOCKT`) |
| `TS_AMMO` | text, 5 cells | `M3 F2`: the ALT mount's rounds (`-` when it draws on energy) and the flares, a digit each (9 at most) |

The texts are `IT_STEXT` on 320x200 - the SMALL FONT (13.4) - and plain
`IT_TEXT` on Hercules, whose 8x8 glyphs are its own small size. The first
three are URGENT (`RPH_NURG` 3, listed first): a lamp that lights for two
frames cannot wait for the round robin (16 instruments, three a frame), so
in every pass whose PFLASH, WARN, PLOCK and LOCKT bytes (`vid_ukey`) moved
within the last seven passes (`vid_upend`: each of three on each of two
pages) they are looked at first, and a redraw of one ends the pass. A pass
whose four bytes stood still for seven passes spends two compares on them.

Each instrument has a 32-byte cache: its RAW key (the values it reads), its
DISPLAY key (a bar's length in pixels, a field's characters, a dot's place
and shape) and its card row. `RRV_V_HUD` draws nothing at all while slot X1 is occupied
(`RRDF_DBG`): the debugger's overlay owns the console then (section 16), and
unloading it sets the mode afresh, so the art and every cache start true.
Otherwise:

1. compares the block - with the NOTE and RRSX after it (`VIV_N`, 80
   bytes) - with the copy the last pass took. Unchanged, the
   frame rate unchanged, and every instrument checked since the copy last
   moved: return - **the IDLE pass**;
2. otherwise looks at the next `VID_CHECKS` (3) instruments in ROUND ROBIN.
   An unchanged raw key costs a compare; a changed one computes the display
   key, and only a changed display key redraws - and **the first redraw
   ends the pass**. At most one instrument a frame, every one looked at
   within N / 3 frames.

A redraw writes each pixel once: a bar only the pixels between its old and
new length (masked end bytes), a field only the cells whose character
changed, from the glyphs `RRSV_GLYPHS` copied at INIT, opaque; the scanner
the saved background with the new dot over the old dot's box, then over the
new one's (bytes both share are written the same value twice).

Measured on MartyPC's cycle counter (the 5150, Hercules and CGA, a fight with
keys held, about 380 frames each): the idle pass **1,034 cycles**; a pass
that redraws nothing about 4,400; a frame's average **5,800 to 7,500** (the
budget is 8,000). A redraw, including the pass around it: a gauge 5,000-7,000, a
horizontal bar 8,000-10,000, the range 6,500-9,500, the scanner
10,000-12,000, the 20-cell message about 25,000 (a field changes a few
cells; the message changes rarely).

**VP (mode 0Dh), and VID on a lone Hercules (8.4),** run the same pass on the
HIDDEN page, right before the flip (15.1), with that page's caches
(rrvidhud.inc's `vid_fhud`, `vid_hswap`, `vid_pgcache`): two sets of the 32-byte caches, and the
round robin's place and the clean count for each, traded when the hidden
page changes. A change of the block or the frame rate makes BOTH pages'
counts stale, so a value that moves is drawn on each page in turn - two
redraws, two frames apart. A bar is a colour a row (`rp_p16_pat`: a role by
row & 3) through set/reset and the bit mask, a field a plane at a time
through the map mask (each plane's byte is `(glyph AND fg^bg) XOR bg` of
that plane), the scanner's background saved per plane. The cockpit is laid
out by the LO layout, which places an INSTRUMENT's text on 8-pixel bytes
there (4 on CGA) and its wells round it; a static LABEL is at any pixel -
VP's `vid_text` shifts a label's cell across two bytes (`vp_tsh`, at the
mode set only), so `OWN`, `SPD` and the rest sit inside their panels as on
CGA. Measured with
the frame (6.4): **11,400 cycles a frame** on average over the recorded
fight, against VID's 7,400 on CGA - the second page's redraws.

### 13.4 The glyphs

A module may not call the kernel, and the desktop's drawing slots are
illegal in a foreign mode (SPEC.md 53.7), so the spine's `RRSV_GLYPHS`
copies `OSAPI_FONT_GLYPHS`' table for 32..95 into VID's bss at INIT, which
runs at the door. Lower case is drawn as upper case; anything else as `?`.

**The SMALL FONT** (Wave 7; the owner: *full-size text is huge on CGA*):
a 3 x 5 glyph in a 4 x 6 cell for 32..95, authored in `tools/rrpanel.py`
(`SFONT`, as rows of `#` and `.`) and emitted as `rp_sfont` - 64 glyphs x 3
bytes, rows 0/1, 2/3, 4/5 as a byte's high and low nibbles (bit 3 the
cell's left pixel) - into the 320x200 builds alone (VIDC, VP). A cell is a
CGA byte: VIDC's `vid_stext` puts a nibble a row through the combination's
nibble table, as `vid_text` does a glyph's two. On mode 0Dh a cell is half
a byte: VP's `vid_stext` draws a PAIR of cells a byte (either changed), its
six rows a plane at a time through the map mask - `(row AND tx) XOR tb`, as
`vid_text`'s glyphs. A small field's x is on a CGA byte and on a mode 0Dh
byte (the LO layout's 216, 240, 288). Hercules keeps the 8x8 glyphs.

### 13.5 The portraits and the comms

The owner's Wave 7 (COMBAT-PLAN Wave 7, its *prototypes* section is the art's
and the comms' source): a portrait of each pilot above the shortened bars,
animated a couple of times a second, and taunts on the message line.

**The data is not in a module.** `REGULUS.ART`, beside `REGULUS.O88` on the
game's disks (`make regulusdisk`), is the portraits of the two pilots in
use - for now VANCE the player's and KRAG every enemy's - in all three
renditions, and the comms' table and text: 4,299 bytes, written by
`tools/rrface.py --art` from `apps/regulus/art/pilots/*.face` and
`apps/regulus/art/comms.txt` (deterministic; `--selfcheck` decodes every
frame and every line again; its docstring is the format, `RRA_*` and
`RRFA_*` in `rrabi.inc`). Slot V's INIT (VIDH, VIDC, VP: `vid_artld`)
reads it whole into the shared **TABLES** segment (8KB, unused until now -
R3D keeps its tables in its own image, 11.4) with `RRSV_FREAD`, unless
TABLES already holds it: INIT runs at the door, so the first door reads it
and none after does, and a real-mode bracket on kern_mega - where
`RRSV_FREAD` is refused - finds it there. So it costs no slot, no module
cache (7.4) and nothing of a module's image; a machine uses 2 x 368 (CGA),
570 + 594 (Hercules) or 2 x 840 (mode 0Dh) bytes of it, and the comms' 699. Without the file the
cockpit has empty portrait wells and no comms, and runs as before. (A part
of `REGULUS.O88` read into TABLES by the spine at the door is the same
thing in one file; it waits for the spine's module-cache work.)

**A portrait** is a BASE and OVERLAYS - an eyes box and a mouth box - and a
FRAME is one overlay a box (`neutral left right blink grimace talka talkb
taunt`); in the runtime asset each box's base pixels are an overlay of
their own, so a frame change is one copy of whole card bytes a box, at most
two a side (`vid_aov`, through the build's `vid_pblit`: a row at a time down
the banks on VIDH and VIDC, a plane at a time through the map mask on VP).
The bases are drawn at the mode set onto the art's page (`vid_pinit`), so a
lone Hercules' and mode 0Dh's page copy carries them to the other page.

**The faces** (`vid_anim`, `vid_aface`): a blink or a glance aside on a
slow schedule (every 1.6-5 s, VID's own COSMETIC xorshift16, `vid_rng` - not
the simulation's generator); a GRIMACE for 1 s when that side is hit hard
(`EV_P_HULL` or `EV2_MSL_P`, `EV_E_HULL` or `EV2_MSL_E`, the packet's
`RRSX_FEV`/`FEV2`); the PLEASED face (`taunt`) for 3 s on a kill
(`EV_E_DEAD`: yours; `EV_P_DEAD`: the enemy's); and while that side
SPEAKS a line, its mouth `talka` and `talkb` in turn, 8 ticks each (2.3
Hz). A face wants a frame; what differs from what THIS page shows is copied
(`vid_adraw`), and on a flipping mode the other page next frame. The
debugger's overlay (16) stops the drawing, as it stops the HUD.

**The comms** (`vid_comm`; `comms.txt`'s proposal in its simplest form): on
a new `RRSX_COMMN` serial - or a new fight (`RRST_FIGHTS` moved: the code 0,
START) - the code's CANDIDATES (`tools/rrface.py COMM_MAP`: the speaker - 0
the own pilot, VANCE's `PILOT` pool; 1 the target's, KRAG's `RAIDER` pool;
2 the ship's `COMPUTER` - a trigger of `comms.txt` and a chance of 256)
give one by the line's HASH (the fight's seed `RRSN_SEED`, the COMM serial
and the code, through one multiply - so the same fight, frame for frame,
says the same lines; nothing of it reaches STATE or a recording), its
chance is tested, and a line of its pool is picked, never the pool's last
again. The rules: START, DEATH and KILL always speak, over any line; the
rest only with no line up, not within 4 s of the last line (`VID_CGAP`)
nor 10 s of their own code's last (`VID_CCOOL`), and by their chance (1 in
2.7 for a hull hit, 5 in 8 for most). A line is up 2.5 s (`VID_CLINE`).

**The message line keeps its priorities**: a line goes out through
`vid_derive`'s two DOORS - `..@vid_dpa`, a two-byte `or al, al` that a
START, DEATH or KILL line patches into a `JMP` to `vid_dcm` (message
0FEh: the line, over everything but a NOTE), and `..@vid_dpb`, the `inc ax`
before ENERGY LOW (and a byte of the next instruction) that any line
patches likewise - so the results, HULL CRITICAL and SHIELDS DOWN keep the
line over an ordinary taunt, and the lower statuses (ENERGY LOW, TARGET
SHIELDS DOWN, TARGET RUNNING, CONTACT FADING) give way to it. With no line
up both doors hold the bytes they were assembled with (`vid_dpsv`): the
message is derived by the instructions it always was. A NOTE (15.5) is over
all of them, as before.

**The option** (5.3, 15.7): `RRO_NOFACE`, F3 `PORTRAITS, COMMS`, 0 (on) by
default. `vid_optap` - at INIT, at the mode set and at `RRV_V_OPTS` - puts
the plain HUD verb (VIDH `vid_vhud`, VIDC `vid_hud`, VP `vp_hud`) in its own
header's `RRV_V_HUD` entry when the option is off or there is no ART, and
`vid_ahud` / `vp_ahud` - `vid_acheck`, then the plain verb - when it is on.
Off, a frame runs the HUD verb there was, instruction for instruction (the
portraits stand at their bases' neutral faces); turned off with a line up,
the line is taken down. `vid_acheck` is the faces' whole cost in a frame
with nothing new: the packet's FEV words, the COMM serial, the fight count
and the clock (`vid_adue`, the next tick anything moves) - some 100 cycles.

### 13.6 What the Wave 7 cockpit costs

Measured (`tools/rrbench.py offcost` against the tree before Wave 7's
drawing, frames 100-103 of the bad scene with no mount fired - `RRQUIET=1
RRTRF=100,101,102,103`, the enemy in the view and the seeker counting -
MartyPC, instruction by instruction; cycles a frame):

| site | Hercules | CGA | VGA | why |
|---|---|---|---|---|
| R3D `r3_draw`: the extension's door | 67 | 67 | 73 | one test a frame: two words of SCENE, `jnz` not taken |
| VID `vid_derive`: the HIT lamp's word | 68 | 68 | 71 | three instructions a pass that sees the block move |
| VID `vid_k1`: `IT_STEXT`'s dispatch | 31 | 157 | 80 | a compare a text instrument looked at |
| VID `vid_hud`: the urgent gate, 9 more words compared | (in the pass's noise) | | | two compares and a test a pass |
| VID `vid_acheck`, `vid_ahud` / `vp_ahud` - the option ON | ~150 | ~145 | ~150 | the faces' look a frame; OFF: none (5.4) |

and with `RRO_NOFACE` 1 (portraits off) no line of `vid_acheck`, `vid_ahud`
or the faces ran on any machine. The rest of those frames' differences was
what moved on the cockpit: the LOCK readout's letters as the seeker counted
(`vid_ktext`, `vid_format`, `vid_stext`: 1-3k a frame while it changes,
nothing while it stands), a glance's overlays. Measured costs of what is
drawn, from the same traces:

| item | cost (cycles) |
|---|---|
| a portrait's frame change, one box | ~2.4k on Hercules (`vid_aov` and `vid_pblit`: 7 rows of the box), ~3k on mode 0Dh (3 rows, four planes), ~1k on the CGA (3 rows) - and the decision round it, when the clock fires (`vid_anim`, `vid_aface` for both sides, `vid_adraw`), ~1.5-2k |
| a small-font field's changed cell | ~0.2k (CGA, a byte); a mode 0Dh pair of cells ~0.8k (four planes) |
| a frame with one missile's mark | ~3.2k (`r3_xtra` 0.6k, `r3_mkdraw` 2.3k with its three spans, `r3_lndrawx`): where the same missile as a line cost 4-5.5k (`r3_lapc`, `r3_line`, `r3_hrow`, `r3_lkof` - the base's trace of the same frames) |
| a flashing object | cheaper than a lit one: two immediates for two loads a face, and one ink |

## 14. Sound (SND, slot S)

The overall plan's 5.1 is the design and the combat plan's 7 Phase 1's
share. `apps/regulus/rrsnd.asm` is the module, `tools/rrsong.py` compiles
its data out of `apps/regulus/music/*.rrs`, and sound is COSMETIC: SND reads
STATE's event word and SCENE and writes nothing another module reads.

### 14.1 Backends, and who claims what

At the DOOR the spine asks what sound there is (`rr_sndprobe`):
`OSAPI_SND_CAPS`' `SND_CAP_FM`, then `SOUND.DRV`'s `SNDV_IDENT` and
`SND_FM_INFO` (SPEC.md 34.12). `RRSV_SNDINFO` answers that without a kernel
call: `RRSNI_TONE` 1 (always), `RRSNI_FM` 2 (a chip), `RRSNI_FMUP` 4 (the game
holds it), `RRSNI_SPKMUS` 8 (the mode in force lets the speaker play music:
the mode table's `rr_modeflg`; flight's is clear), AH = `SND_OPL2`/`SND_OPL3`.

SND's INIT, which runs at the door, picks the backend: `RRSV_FMCLAIM` (FM
verb 5, OPL2 mode: channels 0..7, the tone voice 8 never) and the FM chip
when it is granted, else the speaker. The spine gives the chip back after
the bracket returns (`rr_fmoff`, FM verb 3) whether or not SND's EXIT could.

### 14.2 The service point

**The sound's clock is the rate hook's period count, never the frame.**
The hook counts its periods twice: into the frame loop's word and into the
SOUND-DUE word (section 9). `rr_sndpt`, the service point, takes ALL of
them at once: when slot S is occupied it calls `RRV_S_SERVICE` with AX =
every period since its last call, unless SERVICE's last answer said it may
SLEEP that many and the WAKE WORD is zero. The wake word is a word of a
shared segment SND names at INIT with `RRSV_SNDWAKE` - STATE's event word -
so an event always wakes it: one a simulation tick raised since the last
call (`RRDB_TICKS` moved), because a fight that is not ticking - over, or
held by the host - leaves its last events standing, and those would wake it
every period for nothing. A service makes at most ONE `RRSV_OPLW` (or
tone calls on the speaker), however many periods it covers.

**The service point runs at every opportunity**, which is what bounds how
late a note can be: after every stage of both lists (so every simulation
tick is followed by a service that reads its events); around the mode set
(`rr_video`); and wherever a module's loop runs longer than a period, through
`RR_SNDPOLL` (5.2): SHL's rows (`sh_put1`, `sh_clr1`, so a screen drawn whole
and the setup's ship change), VID's and VP's cockpit art (a row at a time) and
R3D's raster (before each visible face). A check that finds nothing owed is a compare.

**SND keeps time by periods, not by calls.** Every due - a note's, a
pattern's, an effect step's - is an absolute count of periods on SND's own
clock (`sn_now`, advanced by AX), and the next due is the last one plus the
event's length. So a service that comes two periods late plays what fell due
two periods late, and the NEXT note is on the grid: lateness never
accumulates, and the tempo is the rate's whatever the frame rate. In one
service a channel moves straight to what is sounding NOW: an event whose
whole length is already over is not keyed (only its patch and volume are
applied), so a catch-up plays at most one note a channel, and a long gap
skips the time it missed rather than playing it late - the music never lags
behind the action. An effect's steps are applied in order up to now (their
register writes are deltas, so none is dropped, and they go out in the one
batch); after a gap of more than `SN_GAP` (16) periods - twice the longest
sleep - a sounding effect is
dropped instead.

**Before a gap nothing can service, the voices are keyed off**: the spine
calls `RRV_S_HUSH` before `RRSV_FREAD` and `RRSV_FWRITE` reach the kernel (a
disk transfer: F9's save is ~0.8 s on a 5150), so a note is silent through
the gap rather than stuck. The next service skips the missed time and
re-keys each music channel whose note still has `SN_REKEY` (4) periods to
run, so the music resumes in tempo.

### 14.3 What plays

| | FM chip | speaker |
|---|---|---|
| music | channels 0..4, both songs | the song's `spk` channel, its `spk2` where that rests; only where `RRSNI_SPKMUS` (or the host's `RRSNCF_SPKMUS`) allows, and never over an effect |
| effects | channels 5..7, the three GROUPS (0 guns, 1 hits, 2 big); in a group the higher or equal priority replaces | one voice; the higher or equal priority replaces |

The effects and what starts them, in rising priority: enemy bolt, player
bolt, enemy beam, player beam (`EV_*_BOLT`, `EV_*_BEAM`), enemy shield hit,
enemy hull hit, player shield hit, player hull hit, bump, the enemy's jump
out (`EV_E_JUMP`), an explosion (`EV_E_DEAD`/`EV_P_DEAD`); the LOW-SHIELD
ALARM (shield under a quarter, or rrsim's `EV_ALARM`, every 1.5 s) and the
TARGET LOCK (SCENE's object 0 inside |x|, |y| < z/8 of the crosshair, kept to
z/4) are looked at every 6th simulation tick. A finished fight's frozen
events are heard once. The song follows the mode (`sn_msong`): the title,
setup and the result play the title song (on the speaker too: their
`RRMF_SPKMUS`), flight and the demo the combat song.

On the chip a patch is written only where it differs from what the channel
holds, and every A0h, B0h and level is shadowed, so nothing is written
twice: a note is a key-off, its A0h if it moved and its B0h; a slurred note
(`~`) is its B0h alone. On the speaker a music tone is asked for only when
the note changes, for what is left of it plus a margin (`(left + 1) / 2 + 1`
kernel ticks, so it is never cut short of the next note by the kernel's
18.2 Hz clock), and a rest that follows it ends it with an "off" call at
its due: the gap between two notes is the service's latency, not a kernel
tick's phase. An effect's tone runs its step's `(ticks + 1) / 2` kernel
ticks as before.

**The chatter rule** (FM): an effect's ONE-TICK step that is neither its first
nor its last is POSTPONED when the last service sent a batch - its registers
go out on the next tick, in front of the step due then, in one batch. A
glide's run of one-tick steps (the beams' slides, the bolts' chirp) is then
heard at every other step, 55 ms apart instead of 27, and costs half its
batches; nothing is dropped, because a step holds only the registers that
changed. `tools/rrsong.py`'s `Player` applies the same rule, so `rrsong.py
wav` renders what the chip plays.

**The options** (5.3), applied by `sn_optap` at INIT and at `RRV_S_OPTS`
(5.4) - no service reads one. `RRO_MUSIC` 0: `sn_target`'s read of the
wanted song is aimed at `sn_ff` ("none"), and the next service polls, so
the one playing stops and none starts; 1 again, the read is `sn_want`'s and
the mode's song starts from its top. `RRO_SOUND` 0: `sn_optap` stops the
song and keys every voice off once (`sn_play` 0FFh, `sn_hushn`) and makes
SND's own `RRV_S_SERVICE` entry `sn_svmute`, which keeps SND's clock and
answers `SN_SLEEPMAX` and nothing else - no events, no effects, no register
written; 1 again, the entry is `sn_service` and the mode it saw is
forgotten, so the next service
starts the mode's song. The chip stays claimed either way.

### 14.4 The control block

`RRSNC_SIZE` (14) bytes right after SND's context block - at
`RRDB_SLOTSEG[S]` : `RRH_CTX` + `RRC_SIZE`, no symbol map needed:
`RRSNC_REQ` (a song, 0FEh none: the host's), `RRSNC_FXREQ` (an effect, alone:
the host's), `RRSNC_FLAGS` (`RRSNCF_SPKMUS`), `RRSNC_BE` (`RRSNB_NONE`/`_SPK`/
`_FM`), `RRSNC_SONG`, `RRSNC_LAST`, and the counters `RRSNC_NSVC` (calls),
`RRSNC_NPAIR` (register pairs), `RRSNC_NCALL` (OPLW batches and tones),
`RRSNC_NFX` (effects started).

### 14.5 The data: `tools/rrsong.py` and the `.rrs` source

`rrsong.py emit` writes `build/rrgen/rrsnd.inc` (never committed); `rrsong.py
wav` renders a song or an effect on the host through `Player`, the module's
sequencer written again in Python, and a small OPL2 approximation (or, with
`--spk`, the speaker's square wave); `rrsong.py stats` prints what each costs.
The source, a line at a time (`#` comments):

- `patch NAME fb=F con=C m:mult=..,tl=..,ar=..,dr=..,sl=..,rr=..,wave=..,egt=..,vib=.. c:...` - one OPL2 voice;
- `sfx NAME prio=P group=G patch=NAME`, then `fm: HZ/TICKS ...` (glided with the key held; `!` retriggers, `@n` the carrier's attenuation, `~n` the modulator's) and `spk: HZ/TICKS ...` (0 a gap); `slide(F0,F1,N,T)` and `noise(LO,HI,N,T,SEED)` expand to steps;
- `song NAME`, `unit TICKS` (a duration unit), `channel N PATCH [spk|spk2] [fixed]`, `def NAME tokens` (`$NAME` expands it), `pattern NAME` then `N: tokens` lines, and `order NAME[+T] ... [|]` (`+T` transposes all but `fixed` channels; `|` is the loop point, else the top);
- a token is a note (`c4`, `f#3`, `bb2`, `/D` its duration in units, sticky), `~note` slurred, `r` a rest, `-` a hold, `vN` a volume, `p:NAME` a patch; `( ... )xN` repeats.

Compiled: a patch is 11 bytes (modulator 20h 40h 60h 80h E0h, carrier the
same, C0h); an effect `db prio, group, patch, 0 / dw fm, spk`, an FM step
`db ticks, n, n x {code, value}` (a code is a channel register A0h/B0h/C0h
or an operator's, +1 the carrier), a speaker step `db ticks / dw Hz`; a song
`db spk, spk2, 0, 0 / db 5 patches, 0 / dw order, patterns`, a pattern `dw
ticks, 5 x track`, a track `{note, ticks}`, `{60h rest | 61h hold, ticks}`,
`{62h, patch}`, `{63h, level}`, `{64h}` before a slurred note, `0FFh` the end.

The tracks: `music/title.rrs` (A minor, 109 BPM, 44 s) and `music/combat.rrs`
(D minor, 136.5 BPM, 35 s), both original to this game.

### 14.6 What it costs (measured, MartyPC's 5150 at 4.77 MHz)

One `RRSV_OPLW` batch is **3,185 cycles plus 1,077 a register pair**
(fitted over 23 batches of 1 to 11 pairs): almost all of it is
`SOUND.DRV`'s write delays, which count 6 and 35 status reads an OPL2 write
(SPEC.md 34.12.1) - ~210 us on this machine where the chip asks 23. A
SERVICE costs ~1,000 cycles of SND and ~800 of crossing and bookkeeping; a
tick SND sleeps through costs the spine a few compares. The whole service
point, a second of guest time, as a share of the machine:

| | speaker | FM chip |
|---|---|---|
| no music, nothing happening | 0.37% | - |
| the title song alone | 0.86% (host-allowed) | 1.33% |
| the combat song alone | - (not in flight) | 1.63% |
| combat song, the enemy firing | 1.35% | 4.8% |
| both mounts held, fighting | 3.1% | 9.2% |

The budget is 1% (overall plan 5.1 predicted "well under"). The speaker
meets it at rest; the FM chip's music is over it, and about half of that is the
driver's delays: a delay sized to the CPU (an XT's `in` is ~6 us, not 1)
is the change that would bring the songs under it. Until then the songs are
arranged to the price (`combat.rrs` slurs its octaves and keeps its second
pad for the break) and effects in a heavy exchange cost what they cost.

**The chatter rule, measured** (DBG's totals, 16.3: the service point timed
by the PIT, over a whole fight - fighter v gunship, seed 7, Space and X held
from the first tick, 1,070 ticks to the player's death, the Hercules 5150
twin with its AdLib, `os8088_5150_herc_sb_gla`, DBG loaded):

| | before | after |
|---|---|---|
| services | 700 | 722 |
| OPLW batches | 673 | 568 (-16%) |
| register pairs | 2,262 | 2,204 |
| effects started | 137 | 133 |
| the service point's share of the machine | 6.52% | 6.38% |

The host model (rrsim's events of the same fight through `Player`) predicted
729 -> 576 batches. The batches it saved were worth ~3,600 cycles each, as
the fit above says; but **the batches are not where most of the service
point's time goes in a fight**: fitting this run, a service costs some 6,800
cycles before its batch, four times the ~1,800 the table above was built on.
That is the next thing to look at, on the cycle counter.

**Looked at** (an instruction trace of 40 services of the attract demo,
every instruction's cycles by routine, kernel and driver apart): SND's own
part of a service averaged 6,800 cycles. Of it, an effect's start reloaded
its group's patch through the 11-register compare loop every shot, ~3,500
cycles for a patch that had not changed; the walk of the 11-entry event
table ~950 whatever the tick raised; the sleep computation over every group
~600; the music's note writes the rest. Beside it, every BATCH costs the
spine's crossing and service (~1,300), the kernel's `OSAPI_DRV_CALL_AT`
(~1,850) and the driver (~570) before its first pair - fixed prices a
service with fewer batches pays less often. Now the same patch again is two
level compares (`fm_patch`), the event walk ends when the tick's events are
started (`SN_EVALL`), the sleep is the minimum the effect and music walks
leave behind (`sn_fxn`, `sn_next`), and a service covering several periods
sends ONE batch where each period sent its own. A frozen fight's standing
events no longer wake SND every period (14.2).

**The timing, before and after** (MartyPC, the Hercules 5150 twins: the
AdLib's `os8088_5150_herc_sb_gla` and the speaker-only `os8088_5150_herc_gla`,
the speaker's music forced on in flight by `RRSNCF_SPKMUS`). Every music
key-on stamped off the guest's cycle counter and matched to `Player`'s
nominal tick; jitter is a note's offset from the median of its neighbours
within 1.5 s, in steady play (the first 1.5 s after a mode change apart):

| scene, frames a second | FM before: p5 / p95 (worst) | FM after | speaker before | speaker after |
|---|---|---|---|---|
| title, one ship turning, 17 | -21 / +25 (36) ms | -3 / +11 (13) ms | -27 / +15 (34) ms | -5 / +10 (11) ms |
| flight, the enemy near, 16 | -22 / +27 (33) | -3 / +12 (12) | - | - |
| the demo, the gunship close, 11.6 | -41 / +26 (44) | -4 / +14 (20) | -34 / +23 (39) | -4 / +7 (7) |
| empty space, 36 | -1 / +1 (2) | -1 / +1 (2) | - | - |

A note held longer than its length (a stuck note), the worst anywhere:
**746 ms before, 99 ms after** - 99 at the demo's entry, the BIOS mode set
(`OSAPI_FSX_MODE`, ~86 ms on Hercules) being the one gap no poll reaches.
Before, every mode change and every setup ship change held the notes
sounding for the length of a shell screen's draw (SHL's `M1.FRAME` 455-794
ms, VID's cockpit 380 ms) and the backlog cap then dropped all but 8
periods of it, so the music fell behind the action at each one and stayed
there (0.5 s at a setup screen, 0.1 s at a ship change, 0.6 s at a save);
after, the services run inside those draws, a
note is never more than ~45 ms longer than written, and the music stays on
its grid. F9's save (an 820 ms disk transfer): before, the notes hung for
it (622-746 ms); after, they are keyed off before it and the song comes
back in tempo, the notes still sounding re-keyed. On the speaker the
kernel's 18.2 Hz clock no longer ends a note before the next one starts
(it did, by 7-34 ms, every note).

**The price** (the service point whole, from `rr_sndpt`'s call to its way
out - nested polls included, the interrupts that land inside included -
over 8 to 10 guest seconds; the demo is the same recorded fight both times):

| | before: a frame; the machine | after |
|---|---|---|
| combat song alone (the host holds the simulation), 23 fps | 3,135; 1.51% | 3,028; 1.44% |
| a heavy fight, both mounts held, 18 fps | 13,550; 5.28% | 12,691; 4.97% |
| the demo, 11 fps | 20,183; 4.65% | 17,027; 3.85% |

An idle `RR_SNDPOLL` is ~100 cycles; R3D makes one a visible face (8 to 25
a frame), SHL and VID one a row while they draw a screen whole (a shell
screen's draw is 6% longer for its polls and the music it now plays).

### 14.7 kern_mega

In protected mode every sound service is legal (SPEC.md 53.7); in a
real-mode bracket the FM chip works (section 6.3; run on 86Box's mr286 with
a Sound Blaster) and the speaker does not, because `OSAPI_SND_TONE` is not
in the real-mode table.

## 15. The shell (SHL, slot M1), the modes and the black box

`apps/regulus/rrshl.asm`: the title, Skirmish setup, the result, the attract
demo and the save. It draws nothing inside the 3D view and calls no other
module: it hands R3D a SCENE packet, FLT a scenario, VID a note, and the
spine mode requests.

### 15.1 The modes

| row | `RRMO_*` | TICK stages | FRAME stages | flags |
|---|---|---|---|---|
| 0 | `TITLE` | - | `M1.FRAME`, `W2.DRAW`, `V.PRESENT` | `SPKMUS`, `KEYS` |
| 1 | `SETUP` | - | the same | `SPKMUS`, `KEYS` |
| 2 | `FLIGHT` | `W1.TICK` | `W1.FRAME`, `W2.DRAW`, `V.HUD`, `V.PRESENT`, `M1.FRAME` | `KEYS`, `VSET` |
| 3 | `RESULT` | - | `M1.FRAME` | `SPKMUS`, `KEYS` |
| 4 | `DEMO` | `M1.TICK`, `W1.TICK` | as `FLIGHT` | `KEYS`, `VSET` |

`RRMF_VSET`: entered inside the bracket, the mode set is made afresh
(`rr_video`: VID's `PICK` and `SETUP`), so VID's cockpit art and its caches
start true after a shell screen. The door enters `TITLE`.

**`V.HUD` runs BEFORE `V.PRESENT`** (it ran after it until the pages of 8.3
and 8.4 stopped waiting): on a mode that flips, the HUD draws the hidden
page R3D just drew, with that page's caches, and the flip shows both - it
never draws the page just left, which on a VGA is still on the glass until
its retrace. On COMPOSE's modes the order changes nothing: the HUD draws
the card outside the view and the present copies the view.

| in | key | goes to |
|---|---|---|
| `TITLE` | Enter / O / Esc / 20 s (728 ticks) with no key | `SETUP` / the OPTIONS page (15.7) / quits / `DEMO` |
| `SETUP` | Up, Down: the row (you, the enemy, the AREA); Left, Right: its choice; Enter / Esc | -, -, `FLIGHT` / `TITLE` |
| `FLIGHT` | Esc / F9 / F1, F2 (a graphics option, 15.7); the fight's result, 55 ticks on and every checkpoint worked out | `SETUP` / the save / - / `RESULT` |
| `RESULT` | Enter or Esc / F9 | `SETUP` / the save |
| `DEMO` | any key; the recording's end, 72 ticks on | `TITLE` |

Enter in `SETUP` writes `RRST_SCEN` (the two ships, a seed off the tick
counter, `RRSNF_SET | RRSNF_NEW`, the area: 12.6) and asks for `FLIGHT`: FLT's next tick sets
the fight up. SHL learns the mode from the debug block's `RRDB_MODE` through
`RRC_SDS`, as SND does; a mode it has not seen (or a geometry generation it
has not seen) is a screen drawn whole. In `FLIGHT` and `DEMO` it drains the
key queue each frame (Esc over F9 over an option's F key over the first other): a held key's
repeats are in it too.

### 15.2 The screens

Drawn straight onto the card round the view, never inside it, opaque: a
shell screen is entered by blacking everything round the view and drawing a
one-pixel frame outside it, then its text; afterwards only what changes is
drawn (the blinking PRESS ENTER, a choice line and the stats, the message
line). Text is the kernel's 8x8 glyphs (`RRSV_GLYPHS`, at INIT), scaled
whole pixels across and down (the title 2x2 on 200 lines, 4x3 on Hercules'
348); a row of a glyph line is built as a 1bpp mask and put as cells - a
byte on 1bpp, two on CGA through a pixel loop - with an ink, a second ink
and a paper. Mode 0Dh is taken as 1bpp with one bank: the graphics
controller's resting state (8.3) writes the byte to all four planes, white
on black; and with `RRGF_FLIP` every write is made on both pages. The layout is a table by screen
height (`sh_lcga`, `sh_lherc`). On 320 pixels the stat bars are two columns of 17
cells (a 6-cell label, an 11-cell bar) at cells 2 and 21: two cells of
margin either side and between.

The SCENE in `TITLE` and `SETUP`: `RRSF_EXT`, one object 270 hu
(`SH_DIST`) ahead, level 0, yaw by the tick counter (a turn in 512 ticks)
and a fixed tilt of 14/256 turn that shows its back, no backdrop, no lines,
16 dust drifting forward 3 hu a packet. The title shows the three ships in
turn (512 ticks each); `SETUP` the selected row's. Its bars come from
rrsim's presets (`rrsim.inc`'s `fs_pship*`, `fs_eship*`): speed
(`speed_max`, of 3,800), turn (`turn_rate` x 3 >> (`turn_k` + 1), of 26: the scale the duty's bits
<< (5 - `turn_k`) had before 12.5.1, the same bar for every preset),
shield and hull (of 280), guns (the two mounts' `dmg` x 256 / `cool`, of
360; an energy mount's only - `RR_SIMVER` 7's missile, a mount with rounds,
is not counted).

### 15.3 The attract demo

`tests/regulus/fighter-gunship-s7.rrc` rides inside SHL's image. Its start
state goes to `RRST_RSTART` and `RRSNF_LOAD` is set; FLT's next tick takes it,
and from the tick after SHL's `TICK` hands each record's input to
`RRSV_SETINP`, checkpoints skipped. At the stream's end SHL works out the
block's CRC against the file's final one and leaves `600Dh` (agrees) or
`BAD0h` in `RRDB_TRACE`. VID's message slot says DEMO - PRESS A KEY (15.5).

### 15.4 The black box

FLT records every tick's input into `RRST_REC` (12.3). For a save the ring
is a SEGMENT: a start state (`RRST_RSTART`), the sim's tick it was taken at
(`RRSR_T0`, always a multiple of 256) and the checkpoint CRCs since
(`RRST_RCK`, appended as FLT's spread checkpoint finishes: index =
(`SC_cktick` - `RRSR_T0`) >> 8). FLT takes the start state at a new fight;
when the ring fills (1,024 records, or 128 checkpoints) it stops recording,
and at the next tick that is a multiple of 256 it takes a FRESH segment there
(`RRSRF_MID`): the last segment is what a save keeps (overall plan 6.2).

F9 (`FLIGHT`, `RESULT`) writes `FLIGHTnn.RRC`, nn the first free 00..99 (a
`RRSV_FREAD` that answers `FERR_NOENT`; the first is found at INIT, at the
door), in the folder the game was started from, in `tools/rrsim.py`'s .RRC
format: the head, the segment's start state, the ring's records cut at
every 256th tick with a checkpoint after each, the final CRC. The final CRC
is the block's own when every checkpoint is in; in `FLIGHT` a save with one
still being worked out (18 ticks) waits a frame; a FULL ring (whatever the
mode: its recording has stopped while the simulation runs on, so the block
is past its last record), or `RESULT`, writes up to the last checkpoint and
takes its CRC as the final one. The file
is built in SHL's bss (at most ~4.3KB) and written by one `RRSV_FWRITE`
(SPEC.md 53.7: a UI-task write inside the bracket). Inside a real-mode
bracket on kern_mega the write is the spine's to make at the exit (5.2). The
cockpit's message slot (`FLIGHT`) or the result's message line says FLIGHT
SAVED nn, SAVED AT EXIT nn, NOTHING TO SAVE, NO FREE NAME or SAVE FAILED Enn.

Checked: a save mid-fight and one from the result, on the Hercules, CGA and
VGA twins under MartyPC, read off the guest's B: (`tools/os88flush.py`) and
replayed by `rrsim.py play` to the guest's own block CRC; and the ring
FILLING (DBG's input fuzz, 16.3: a new input every tick), a save while it is
full, the fresh segment at the next 256th tick, and a save from that segment,
each replayed by `rrsim.py play` (section 16.4 has the run). On kern_mega
(Bochs), a save from FLIGHT inside a real-mode bracket: SAVED AT EXIT, the
file written by the spine after `OSAPI_FSX_RUN` returned, on C: and on B:,
replayed by `rrsim.py play`.

A segment that starts mid-fight (`RRSRF_MID`) is replayed from
`RRST_RSTART`, not from `new_state`: `rrsim.py ring DUMP` reads the flag and
takes the start state from the dump, as a save does.

### 15.5 The NOTE

`RRSI_NOTE` (SCENE, right after the instrument block): db a serial, db 0,
`RRSI_NOTEN` (20) characters, NUL-padded. While the serial is not zero
VID's message slot shows the text over every message it derives (13.1); a
new serial redraws it. SHL clears it after 110 ticks and at every mode
change.

### 15.6 What it costs

SHL is 6,852 bytes of image and 5,632 of bss (51% of M1; the options page
and the F keys of 15.7 took 719 and 16). A shell frame is
SHL's packet (four multiplies), R3D's draw of one ship and VID's present;
the screens are drawn at a mode change (the clear round the view is ~16KB of
card on CGA, ~30KB on Hercules) and otherwise a few cells at a time. Not
measured on the cycle counter yet.

### 15.7 The options: the page and the F keys

Clear Skies' convention (SPEC.md 88.13.5, 88.13.10) as far as it applies:
**the F keys are the GRAPHICS options**, one key an option, each a toggle;
the page shows every option with its key beside it; F9 (the save) and F10
(the debugger, the spine's in every mode) are taken. Sound and music are not
graphics options and have no key.

| key | option (5.3) | values | default |
|---|---|---|---|
| F1 | `RRO_ILACE`: BACKDROP INTERLACE (11.3.1) | OFF, ON | ON on Hercules, OFF on CGA, EGA and VGA |
| F2 | `RRO_DUST`: STAR DUST | 16, 12 | 16 |
| - | `RRO_SOUND`: SOUND | OFF, ON | ON |
| - | `RRO_MUSIC`: MUSIC | OFF, ON | ON |
| F3 | `RRO_NOFACE`: PORTRAITS, COMMS (13.5) - the faces' animation and the taunts | ON, OFF (0 is ON) | ON |
| F4-F8 | free: the next graphics options | | |

**In flight** (`FLIGHT`) an option's F key flips it through `RRSV_OPTSET`
and says where it landed on the cockpit's message line - the NOTE (15.5),
which VID already shows over its own messages for 110 ticks: `INTERLACE
ON`, `INTERLACE OFF`, `STAR DUST 16`, `STAR DUST 12`, `PORTRAITS ON`,
`PORTRAITS OFF`. It takes effect on the
next frame: the spine calls FLT's options verb at this frame's end (5.4),
and R3D erases and lists each box as it was drawn (11.3.1), so no full
redraw is needed and none is made. FLIGHT looks for an option's key only in
a frame that has a key (`or ax, ax` first).
`sh_keys` keeps an option's F key over an arrow's repeat in the frame's
queue (Esc over F9 over an F key over the first other).

**The OPTIONS page** is the title's second page: **O** on the title
(`O OPTIONS  ESC QUITS` says so), drawn round the view like every shell
screen (15.2), with the gunship turning over a planet in the view (the
PLANET area's, interlaced as the option says), so the interlace is seen as
it is set. A line an option - `F1 BACKDROP INTERLACE  < ON  >`, the key,
the label, the value, the selected line black on cyan with its arrows - and
`ARROWS CHANGE  ESC BACK`. Up and Down choose the line, Left, Right or Enter
flip its value, an option's F key flips that option, Esc is the title again
(and the title's 20 s to the demo start over). Laid out by the screen's
height like the setup (`L_C0`, `L_CP`, `L_CHY`): on 320 pixels (CGA, and
VP's mode 0Dh) five lines of 30 cells at rows 140 to 176 - 40 pixels of
margin either side - and the hint at 189; on Hercules the header OPTIONS
above the view (setup's place), the lines 16 rows apart from 238, the hint
at 324. Adding an option is 5.4's list. The table of options (`sh_otab`: the `RRO_*`, its key, its label,
its NOTE's words, its two values) is the one place an option is added.

Measured (a boot on each of `os8088_5150_herc_gla`, `os8088_5150_cga_gla`
and `os8088_xt_vga`, keys typed into the bracket): O to the page, Right
flipped the interlace, Down and Right set 12 particles, Esc, Enter, Enter
to a fight, F1 flipped the interlace again with its NOTE on the glass; Esc
out of the bracket (`REGULUS.CFG` written), the window closed and the game
opened again: the record read back from the file was the one left.

## 16. The debugger (DBG, slot X1)

`apps/regulus/rrdbg.asm`. **It is never resident in play**: nothing loads it
but **F10** (any mode, section 6.2) and the host's `RRMB_LOAD` `RRM_DBG`, and
F10 again (or `RRMB_UNLOAD` 5) takes it out. Absent, it costs the frame loop
nothing but the taps' not-taken branches it always cost. Loading it is a
copy out of the module cache (7.4), so it works in every bracket and reads
no disk.

### 16.1 The overlay

A band of 40 x 7 cells of the kernel's 8x8 glyphs (`RRSV_GLYPHS` at INIT,
which is legal inside a bracket: SPEC.md 53.7), white on black, opaque, at
the BOTTOM of the screen and centred across it: on CGA it is the whole
console under the view (rows 144..199), on Hercules a 320-pixel band in the
console's lower half (rows 292..347). It is drawn straight onto the card at
`RRT_FRAME_END`, when every stage of the frame is done, never inside the
view, so R3D's and VID's dirty lists are untouched. While it is up VID's HUD
draws nothing (13.3). It is refreshed once a WINDOW - 36 ticks (about a
second) or 64 frames, whichever comes first - and only cells whose
character changed are drawn; in a mode with no HUD (title, setup, result:
SHL draws round the view there) and after a mode or geometry change the
whole band is drawn again. VP's mode 0Dh is taken as 1bpp, one bank: the
graphics controller at rest (8.3) writes the byte to every plane, white on
black, and every cell drawn is drawn on both pages (`RRG_VSEG` and
`RRG_VSEG1`, a segment each: 8.3), so
the band is on the glass whichever page VP shows. Row 0 names the adapter by
its mode: `HERC`, `CGA`, and for mode 0Dh `VGA` (`RRGF_VGA`) or `EGA`.

| row | shows |
|---|---|
| 0 | the adapter and screen (`HERC 720X348`), the sound backend (`FM`, `SPK`), the heap's free KB at the door (`RRI_FREE`), the last `RRE_*` |
| 1 | the mode, the tick counter, frames a second (tenths) and ticks a frame over the window |
| 2, 3 | THE STAGES, in thousands of 4.77 MHz cycles a frame (PIT counts x 4), over the window: `SIM` (every tick of the frame), each FRAME stage by name (`W1F`, `W2D`, `V.P`, `M1F`, `V.H`: slot and verb), `SND` (the service point), `SPN` (the spine, the requests and the WAIT for a rate period: a machine with time to spare shows it here) |
| 4 | the last checkpoint: `CRC` and the tick it is of, the checkpoints so far, the boundary crossings of the last frame, and DBG's own share of the window (`RRI_TDBG`) |
| 5 | the black box (12.3): records used of 1,024, ticks recorded, `T0`, checkpoints in the segment, `F` full and `M` a mid-fight segment |
| 6 | the slots: each occupant's image + bss in KB (`-` empty) |

### 16.2 What it reads

The debug block through `RRC_SDS` (`RR_DBG_OFF`), the INFO record
(`RRSV_INFO`), STATE's checkpoint and ring words, each loaded slot's header
(`RRH_IMAGE` + `RRH_BSS` through `RRDB_SLOTSEG`), and its own geometry
record. It writes the card's band and nothing another module reads, except
the input word when the host fuzzes (16.3).

### 16.3 Its mailbox commands (`RRMB_DBG0` on)

| n | command | in | out |
|---|---|---|---|
| 16 | `RRMB_DBG_INFO` | - | RES0 = DBG's version word, RES1 = fuzzed ticks still to come |
| 17 | `RRMB_DBG_FUZZ` | ARG0 = a seed, ARG1 = ticks | for the next ARG1 ticks every tick's input is `(lcg >> 8) & 0Fh` - the four steering bits - of the spine's LCG (25173, 13849) from ARG0, given with `RRSV_SETINP` at `RRT_TICK_IN`. It is how the ring is filled on purpose: a new record nearly every tick |

Any other number answers `RRMB_NONE`.

**The totals**, for a host that wants more than one window: DBG's bss starts
at its image's end (`RRH_IMAGE`, through `RRDB_SLOTSEG[X1]`) with dd
counters that only grow - the eight accumulators of row 2 and 3 in their
order (`SIM`, five stages, `SND`, `SPN`), then DBG's own counts, frames and
ticks - summed over every whole window since the load. Two reads of them a
minute apart are that minute measured.

### 16.4 Measured

On the 5150 twins under MartyPC, in flight (a fresh fight, Space held; the
overlay as photographed is in this wave's report): Hercules 12.2 frames a
second with `W2D` 265.7, `V.P` 35.8 and `SIM` 26.2 thousand cycles a frame
and DBG 7% of the machine; CGA 17.5 frames a second, `W2D` 171.0, `V.P`
24.7, DBG 9%. Over a whole heavy fight on the Hercules twin (14.6) DBG took
11.3% of the machine: its taps (about nine a frame at 25 frames a second)
and the once-a-second refresh. The stages it shows exclude all of it.
