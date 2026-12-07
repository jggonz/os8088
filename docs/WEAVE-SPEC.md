# Weave & Loom — web-style apps, compiled to a bundle, interpreted natively (`apps/weave/`)

**The binding contract for the Weave family.** It stands to `apps/weave` as
`docs/C64-SPEC.md` stands to `apps/c64`: every byte offset, opcode number,
atom id, refusal sentence and layout the family depends on is pinned here,
and the change goes in here *before* it goes in the code. The design record —
why each fork was decided, the judged alternatives, the deferred items — is
`docs/plans/completed/WEAVE-PLAN.md`.

It lives outside SPEC.md on the C64 precedent. **A bare `§N.M` in this file
is a section of THIS file**; SPEC.md's sections are always cited in full as
`SPEC.md §N`, and other documents by name (`C64-SPEC §1.4`,
`WEAVE-SPEC §2.2` from outside). `tools/checkdocs.py` resolves all three.

Three implementations are written from this document and from nothing else:
`tools/weavesim.py` (the host reference — parser, compiler, packer, both
VMs, layout and cost model), `tests/unit/t_wab.py` (an independent reader of
the bundle format, sharing no code with the packer — the
`tools/wordfmt.py`/`tools/os88doc.py` pattern), and the 8086 runtime itself
(`apps/weave/`, `apps/loom/`). **If an implementer has to guess a byte, this
document has a bug**; fix the document first.

Every number in this file is either measured (and names its source), taken
from the platform's own constants (and cites the section that owns them), or
pinned here as this contract's own decision. All multi-byte integers in every
structure this file defines are **little-endian** — the 8086's own order.

---

## 1. The family and its shape

### 1.1 What Weave is

Weave runs **web-style applications** — markup, script, formulas — on a
4.77 MHz 8088 by inverting the browser: the components are native (an
os88ui-wrapped form set, a band-composed spreadsheet grid, a worker-driven
sprite canvas), and the app's markup and script are **compiled at pack time**
into one `.WAB` bundle that the runtime interprets as a display list plus
event-handler bytecode. Nothing on the machine ever parses WML or WJS text;
the machine interprets bytecode, walks a compiled UI stream, and draws
through the same priced primitives every shipped app draws through
(CLAUDE.md's cost table; PERFORMANCE.md Part 2).

Loom closes the loop: an in-OS IDE that edits the sources and packs the
bundle on the machine, **byte-identical** to the host packer (§11), so the
whole develop–run cycle lives on the target with zero new kernel bytes.

### 1.2 The pieces

| piece | what it is |
|---|---|
| **`WEAVE.O88`** | the runtime. A C package (`CC_PACKAGE(weave,weave,WEAVE.OVL,$(BUILD)/WEAVE.WSM,part)`, SPEC.md §73) with hand-written 8086 cores for the hot loops, and **its two modules below carried inside it as lazy parts** (§1.2.5). Opens one `.WAB` per instance. Measured on this tree: image 43,324 + bss 9,296 = **52,620 resident** against SPEC.md §20.1's 61,440-byte ceiling (`APP_MAX_SIZE`); `os88pkg.py` prints the count on every build. 55,000 bytes is the overlay-split trigger (SPEC.md §73.14). One file of 42,098 bytes on a disk |
| **the overlay** | the runtime's one overlay (15,250 bytes; part 1 of `WEAVE.O88`, the file `WEAVE.OVL` until §1.2.5): refusable, UI-task-only paths — the tenant list is §1.2.1. Nothing an event handler needs mid-run lives here, with the one stated exception |
| **the canvas core** | the runtime's **canvas core** (§1.2.2; part 0 of `WEAVE.O88`, the file `WEAVE.WSM` until §1.2.5, and still that name as a build artefact): a second, RESIDENT segment (5,087 bytes), fetched ONCE at open and only when the bundle declares a `<canvas>`, far-called from the worker as well as from the UI task. Not an overlay: an overlay is refusable and on-demand, this is neither — `cc_ovneed` refuses a worker outright (SPEC.md §73.14), and every byte in here runs per frame on one |
| **`LOOM.O88`** | the IDE. A separate native package (the WORD/CWORD precedent: two things may not answer to one name). Note Pad's editor engine with prefix `lm_`, taken from `apps/cword`'s C realisation of it and not from `notepad.asm` (§1.2.3), a file-list sidebar, one editor pane, and its two modules below carried inside it as lazy parts (§1.2.5). Measured: 42,960 + 5,034 = **47,994 resident**, 13,446 under the ceiling. One file of 52,847 bytes on a disk |
| **LOOM's overlay** | Loom's one overlay (34,573 bytes; part 1 of `LOOM.O88`, the file `LOOM.OVL` until §1.2.5): the WML compiler, the WJS compiler, the FX pre-compiler, the atom interner, the bundle writer, About, New/Open Project. Pack is a menu command and menu commands may refuse — the canonical overlay tenant |
| **the preview module** | Loom's **preview module** (§1.2.4; part 0 of `LOOM.O88`, the file `LOOM.WPV` until §1.2.5): a second, RESIDENT segment carrying WEAVE's flow walk and component painter, compiled a second time out of the same source, fetched once the first time Preview is opened. The canvas core's lifecycle; the difference is that this one is compiled C, so its header carries a `.bss` word, its part carries that bss as zeros and it zeroes the region itself on first entry |
| **`apps/weave/*` shared source** | what LOOM compiles out of WEAVE's tree, as SOURCE and never as a copy (SPEC.md §20.5.1 — this platform's only code-sharing mechanism): `wflow.c` and `wpaint.c` (the flow walk and the painter, into `LOOM.WPV`), `wdraw.inc` (the paint and hit-test cores, assembly because they run under the gfx lock once per callback), `wblob.inc` (the claim accessors), `wnum.inc` (§5.1's conversion), `watom.c` (§2.7's atom accessors), `weave.h`, `wpvabi.inc`/`wpvabi.h`, and `wfxc.c`, which is LOOM's whole FX pre-compiler. One description of the picture, two copies of the object code; **never a second copy of the text**, because two layouts that must agree cell for cell (§12) is the failure §11's byte-identity rule exists to prevent, said about code |
| **`tools/weavesim.py`** | the host reference implementation (the `tools/htmsim.py` precedent): parser, compiler, packer (`--pack`), WVM and FX interpreters, flow-walk layout, gfx-call cost model (`--costs`, §14), `--render` (with `--preview`, `--cells`, `--card`, `--adapter`), `--catalog`, `--emit-optab`, `--emit-foldtab`, `--emit-foldtab-c`, `--emit-vmcorpus`, `--emit-fxcorpus`, `--emit-cvcorpus`, `--selfcheck`. Deterministic, byte for byte |
| **`tests/unit/t_wab.py`** | the independent second reader of `.WAB`, written from THIS file, sharing no code with any packer |

What runs where at run time: kernel callbacks (`W_ONCLICK`, `W_ONKEY`, …,
all under the gfx lock) are handled **entirely natively** — hit-test, widget
arm/fire, caret, selection XOR, scroll — and only ENQUEUE an 8-byte event
record into the VM's ring (§4.9), post `OSAPI_WM_WAKE`, and return. The WVM
drains the ring in adaptive `OSAPI_WM_ONWAKE` slices (§4.10). One worker
task exists only while a `<canvas>` game runs (§6.10) and obeys
SPEC.md §20.6 to the letter — it never touches a file, a memory slot, or
anything a worker may not.

#### 1.2.1 The overlay's tenants

The split is by **FREQUENCY** and not by size (SPEC.md §73.14): a keystroke's
path stays resident, a once-per-open or once-per-command path can go out,
because a menu command may refuse and a keystroke may not. The tenants
(`ovl_*` in `apps/weave/*.c`; `tools/cc8086.py` moves them):

| tenant | how often it runs |
|---|---|
| Bundle Info (verbose diagnostics) and About | a menu command |
| **the bundle validator** (§10.4) | once per open; the runtime's largest single body of code |
| **the load path** — the size probe, the capability tests, the directory search, the claim and the read, the component birth state, the field pool's assignment, the menu build, the VM bind and §2.6.2's module-init call | once per open, and once per `^R` (§1.7), which is a COMMAND keystroke and not an editing one |
| **`saveState` / `loadState`** (§8.3) | a builtin, so MID-RUN — the one stated exception, below |
| **the grid's load path** — the grid claim, the CELLS section read into the cell store, the formula cells' pool slots and the first recalculation's arming (§5.6) | once per open, inside the load path |
| **the formula bar's COMMIT** — §6.9.3's classification, §6.9.2's compiler and the cell write | once per Enter in the bar; a human's gesture, never a script's. Its refusal already has a meaning (§6.9.2's `Formula:` line), a script cannot reach it (§8.5), and the compiler and commit are ~6,000 bytes the resident image did not have room for |
| **the canvas load path** — `WEAVE.WSM`'s read and bind, the palette (§6.10.7) | once per open, inside the load path |

Everything else the runtime does — the painters, the band composer, the two
VMs, the display conversion, the selection, the sliced recalculation, the
event ring — is on a keystroke's or a handler's path and stays resident.
**The flow walk's natural sizes (§7.3) are the obvious next candidate and are
disqualified**: a card switch runs the walk from inside a handler (§6.12), so
the walk is mid-run by design and moving it would put a refusable call on the
path a running script takes.

**`saveState`/`loadState` are the one exception to "nothing an event handler
needs mid-run", and it is stated rather than stretched.** A script calls them
from inside a slice, which is exactly the case the rule protects. Three things
make them the exception and nothing else is:

- **The refusal already exists and is already the answer.** §8.3 says the
  pair returns false — never a crash — on refusal (no room, no file, no
  `SYSTEM/APPDATA`, write-protected disk). A module that will not load is
  one more reason the state was not written, on a path the app already
  handles. Every other mid-run body would have to invent a meaning for a
  refusal.
- **They are already the slowest thing a handler can do.** Both take a
  transient claim and touch a floppy — ~400 ms of `int 13h` on the target
  (CLAUDE.md's cost table) — so one more module read is a fraction of a cost
  the app author already chose to pay.
- **They cannot be called from a worker**, so the overlay's UI-task-only rule
  (SPEC.md §73.14) is met by construction: §8.3 puts them on the UI task
  inside the ONWAKE slice, and SPEC.md §20.6 rule 7 is why.

An implementation that moves anything else mid-run has to write a paragraph
like this one for it, and if it cannot, the body stays resident.

**What a refused overlay costs, per tenant, is stated rather than
discovered.** A refused load returns 0 (`apps/cc/crt0.asm`), so every tenant
whose natural answer is a pointer or a count has to answer "did it run"
separately from "what did it say" — the validator's `const char *` where 0
means VALID is the worked example (§10.4). With the validator and the load
path out, an overlay that cannot be fetched means **no bundle opens at all**,
refused with the sentence naming the overlay rather than the bundle (§10.3),
and `op_fetch`'s toast saying why (memory, the read, or the program's disk
gone from its drive). Since §1.2.5 it cannot be a MISSING file: the overlay is
part 1 of `WEAVE.O88`, fetched from the folder the package was launched from,
so the case a disk could produce by losing a file is gone with the file.

#### 1.2.2 The canvas core — resident, and part 0 of the package

**Why a second segment and not the overlay.** SPEC.md §20.1 caps a package's
image + bss at `APP_MAX_SIZE` = 0xF000 = 61,440 bytes, a kernel constant a
package author may not raise, and the runtime is within a few hundred bytes
of it (§1.2). The canvas code — mask composition, dirty-band emit, the frame
loop, AABB, the key poll and the staging ring — **all runs on a WORKER task,
per frame**, and SPEC.md §73.14's overlay is loaded on demand by
`cc_ovneed`, which **refuses a worker at its first instruction**: the load
claims memory and reads a floppy, both forbidden by SPEC.md §20.6 rule 7, and
the return-stash LIFO is correct for one task only. So not one byte of it can
be an overlay tenant; the tenant list is not full, it is inapplicable.

The answer is CLAUDE.md's own hard rule — *a C package that does not fit gets
a second segment, not a bigger one* — read through the two precedents this
tree has for a second segment that is **not** an overlay: SPEC.md §68.10's
former `WORD.OVL` (an ASSEMBLY module beside the package, DS still the package's)
and `C64.ROM` (a sidecar read at launch into a claim, C64-SPEC §14).
The canvas core is the first and takes the second's lifecycle - and, since
§1.2.5, the second's resolution too: `C64.ROM` became part 0 of `C64.O88`,
and the canvas core (shipped as the file `WEAVE.WSM` until then) is part 0 of
`WEAVE.O88`. The alternatives are priced in
docs/plans/completed/WEAVE-PLAN.md §2.9.

- **A separate `nasm -f bin` assembly at `org 0`**, built from
  `apps/weave/wcanvas.asm`, which `%include`s `apps/weave/wspr.inc` (the
  composer) and `apps/weave/wwork.inc` (the frame loop). It is **not** part of
  the package's one translation unit (SPEC.md §73.1) and names no package
  label; the two agree about nothing except this section's ABI
  (`apps/weave/wsmabi.inc`, `%include`d by both).
- **Fetched ONCE, at open, by the UI task**, from inside §1.2.1's load path —
  and **only when the bundle's header sets `WABF_CANVAS`**. A bundle with no
  canvas never asks for the part, never claims for it, and pays nothing: not
  a byte of heap, not a disk revolution, not a KB of §10.1's arithmetic. The
  fetch is `w_partfetch` (`apps/weave/wfetch.inc`): `op_fetch` of the lazy
  row, standing in the folder `WEAVE.O88` was LAUNCHED from for the read
  and coming back - because a bundle double-clicked anywhere else leaves the
  instance standing beside the bundle (SPEC.md §54.9), and the package's own
  file is not there (§1.2.5).
- **Resident from that moment until the instance closes or reloads.** No
  unload, no re-read, no refusal after open. That is the whole difference
  from an overlay and it is what makes the module callable from the worker.
- **DS is the caller's on entry and the module never changes it for the
  caller.** Inside a call the module switches DS to its OWN DATA SEGMENT for
  the body's duration and restores it: the word at `WSS_MYDS` in its state
  block, which the package stamps (`wcv_bindmod`) before the first verb and
  again whenever the claim moves. That is the claim's segment - CS's value on
  a real-mode kernel - and on kern_mega the claim's DATA selector, where CS
  is a read-only code alias: the module took DS from CS (`push cs / pop ds`,
  and a `cs:` store) until ABI 3, two completed #GP fixups a verb and ~110
  verbs a second of PONG (docs/plans/KERN-MEGA-PLAN.md 14.163). ES = its
  own data is `push ds / pop es` for the same reason. It holds **no**
  package-DS pointer across a call.

**The layout.** The module begins with an 8-byte header, and the entry point
is at a fixed offset so the package can far-call it with a dword it assembles
itself:

| offset | size | field |
|---|---|---|
| +0 | 2 | magic `0x5357` (`'W','S'` little-endian) |
| +2 | 2 | ABI number — `WSM_ABI` (currently 3: `WSS_MYDS`, above), from `apps/weave/wsmabi.inc`, which BOTH assemblies `%include`. Bumped for ANY change to a verb, a register contract or a layout in §6.10.3–§6.10.4 |
| +4 | 2 | the module's own size in bytes, from its last label |
| +6 | 2 | the byte offset of the module's STATE BLOCK (§6.10.4) within the module image |
| +8 | — | **the entry**: `WSM_ENTRY` = 8, far-called, `AL` = verb (§6.10.3) |

**The stamp is RETIRED with the file** (§1.2.5). It was three words - the
magic, `WSM_ABI` and the module's size against `WSM_SIZE` - and what it caught
was a stale PAIR: a rebuilt `WEAVE.O88` beside an old `WEAVE.WSM`, which a
file copy could produce. A part is bytes of the package's own file, located by
a table in the image it was built with, so there is no pair to go stale, and
`op_fetch` already refuses a stream that does not expand to exactly the row's
length (SPEC.md §20.13.4). The header words stay in the module: the magic and
the ABI number cost nothing and `wcanvas.asm` asserts its own layout with
them, `+6` is how the package finds the state block, and `WSM_SIZE` - written
into `build/wsmsize.inc` from the module before the package is assembled - is
still what §10.1's before-any-I/O arithmetic adds.

**The refusal.** A bundle that declares a canvas and cannot get its module
refuses at open the way §10.3 says - window up, the sentence in the content
area, the status row keeps it, the toast fires too:

> `WEAVE could not load its canvas core.`

and `op_fetch`'s own toast has already said why: `Not enough memory`, `Cannot
read my parts`, or `No disk to read from` when the program's floppy is no
longer where it was launched from.

**What it costs, counted.** One more heap claim while a canvas app is open —
§1.4's ladder counts it — and `ceil(WSM_SIZE/1024)` KB (5KB today) added to
§10.1's `ask` when and only when `WABF_CANVAS` is set. While the fetch runs
the claim is briefly the read's window - the packed 3,205 bytes sitting above
where they expand, cluster-rounded (SPEC.md §20.12.7.4) - and it is shrunk to
the 5KB as soon as the part is in. The claim MOVES until the worker is hired
and is pinned from then on, because the worker runs inside it (§1.2.6).

#### 1.2.3 The editor transplant is `cword`'s, not `notepad.asm`'s

SPEC.md §68 transplanted Note Pad's text engine into Word by renaming
`np_` → `wd_`, and that worked because moving assembly is *"a matter of
moving its text rather than rewriting every data reference in it"*
(SPEC.md §68.10). **That property does not survive a change of language.**
`apps/notepad/notepad.asm` is one flat namespace of 243 procs whose state is
thirty-five hand-numbered `equ os88_image_end + N` offsets, whose document
lives in a heap claim behind a `DS` swap, and whose wrap and height debts are
paid by a worker task that SPEC.md §20.6 forbids from touching a file. Every
field LOOM's C reads would need a cdecl shim on top of that: a few hundred
bytes of shim and an unbounded amount of risk in exactly the defect class an
emulator cannot show.

`apps/cword` is the same engine already across that boundary: SPEC.md §73.12
carries Note Pad's architecture in C — a flat buffer with an offset caret, a
visible-row line table rebuilt per repaint, a per-cell glass shadow driving a
changed-column span, one opaque `font_run` per dirty row with the padding
doing the erase, blit scrolling with the vacated row poisoned, and an XOR
caret banked at its own position. LOOM takes THAT, with prefix `lm_`, and
drops what a source pane has no use for: the CHP/PAP dictionaries, RTF, Page
view, the ribbon, the ruler, and `cwtype.inc` — a monospaced pane has no
proportional face, so there is no per-character loop left for SPEC.md §73.11
to force into assembly (fit is width/8, pen is cell×8, hit is px/8).

#### 1.2.4 The preview module — resident, and part 0 of LOOM

**Why an overlay is the wrong instrument here, which is not the same as its
being full.** SPEC.md §73.14 moves **code** into a module beside the package
and leaves *"every global, literal and bss byte it names resident and
DS-relative"*. What does not fit in LOOM is the **data**: `wflow.c`'s output
table is `W_MAXLAY` × 10 = 2,500 bytes, `wpaint.c` names six more tables
keyed by comp_id (`w_lpos`, `w_lsel1`, `w_ctext`, `w_cval`, `w_cvold`,
`w_cflag` — 2,159 bytes with the list-override pool and the staged string),
and the module measures **5,268 bytes of `.bss`** against LOOM's few hundred
spare. An overlay cannot move one byte of that. The alternatives are priced
in docs/plans/completed/WEAVE-PLAN.md §2.10.

So: a second segment, and a resident one — §1.2.2's lifecycle almost
unchanged, and the three places it differs are stated:

- **A separate compilation AND a separate `nasm -f bin` assembly**, built from
  `apps/loom/lmpvmod.c` and `apps/loom/lmpvmod.asm`. It is not part of LOOM's
  one translation unit (SPEC.md §73.1) and names no package label; the two
  agree about nothing except this section's ABI, in `apps/weave/wpvabi.inc`
  (with `apps/weave/wpvabi.h` its C copy, guarded by `%if` in **both**
  assemblies). It is the first C second segment in this tree, so it does not
  go through `apps/cc/Makefile.inc`'s `CC_PACKAGE` — that macro builds a
  PACKAGE (a 32-byte `O8` header, an entry the loader calls, callback
  trampolines) and a module has none of those. What it does share with a
  package is the same `smlrcc`, the same `tools/cc8086.py` gate (SS ≠ DS, no
  `&local`, no `movs`/`stos`, 96-byte frames), and `apps/cc/os88thunk.asm`.
- **Fetched ONCE, on the UI task, the first time Preview is opened** — from
  `lm_prev_on()` and deliberately **not** from inside the paint, because a
  claim and a floppy read under the gfx lock is seconds of held lock on the
  target machine. By the time `W_PAINT` far-calls the module, the module is
  either resident or known to be absent. A LOOM instance whose user never
  opens the pane pays nothing. The fetch is the canvas core's door,
  `w_partfetch` (§1.2.2), shared as source: `File > Open Project` walks the
  instance into the project's folder, and `LOOM.O88` is in the one it was
  launched from.
- **Resident from that moment until the instance closes.** No unload, no
  re-read, no refusal after the first success — which is what makes it safe
  to far-call from a paint.
- **DS is the caller's on entry and the module never changes it for the
  caller.** Inside a verb the module sets DS = CS for the body's duration and
  restores it, so the compiled C is ordinary C against its own statics. SS is
  LOOM's task stack, never the module's. `OSAPI_*` are `KERNEL_SEG:offset`
  far immediates, so the module calls the kernel directly and needs no vector
  back into the package.

**The layout.** Eight bytes of header, then the entry at a fixed offset:

| offset | size | field |
|---|---|---|
| +0 | 2 | magic `0x5057` (`'W','P'` little-endian) |
| +2 | 2 | ABI number — `WPV_ABI`, from `apps/weave/wpvabi.inc`, which BOTH assemblies `%include` |
| +4 | 2 | the module's own image size in bytes |
| +6 | 2 | **bytes of `.bss` past the image** |
| +8 | — | **the entry**: `WPV_ENTRY` = 8, far-called, `AL` = verb |

**The bss word is where this differs from the canvas core, and the
difference is the whole difference between an assembly module and a C one.**
`apps/weave/wcanvas.asm`'s state is initialised bytes inside its own image, so
its claim is exactly the file. This module is compiled C with a `.bss` the
file does not carry, so **the claim is image + bss** and **the module zeroes
the tail itself on its first entry** — a flag in its `.data`, which is the
only place such a flag can live, because a flag inside the region being
cleared cannot say whether the region has been cleared. Claim the image's
size alone and the walk's layout table lands outside the claim: a module that
draws one correct picture and then writes over the heap. **As a part, that
is the Makefile's to get right**: `op_fetch` shrinks its claim to the row's
`len`, so the part `os88pkg.py` is handed is `build/lmpvpart.bin` - the module
followed by its bss as zeros, read out of its own header (`+4`, `+6`) - and
LZ4 makes those 5,234 zeros a few dozen bytes of the file.

**The verbs.** Entered by `call far`, `AL` = the verb; `BX`/`CX`/`DX` its
arguments; `AX` the answer; `BP`, `DS`, `ES`, `SI`, `DI`, `SS:SP` and `DF` as
they arrived.

| verb | |
|---|---|
| `WPVV_PAINT` = 0 | `BX` = the staged bundle's claim segment, `CX` → a parameter block in the CALLER's DS, `DX` = the window. out `AX` = 1 the card was walked and painted, or 0 with a `WPVE_*` code in `AH` |
| `WPVV_ABOUT` = 1 | out `AX` = `WPV_ABI`. The one verb that needs no bundle, so a caller can say which module is actually loaded rather than which one it asked for |

`WPVV_PAINT`'s block is five words in the caller's DS — the pane's `x`, `y`,
`w`, `h` in screen pixels and the card index (1-based; 0 = the bundle's own
entry card, §2.2). **It is a RECT and not a window, and that is the one thing
this module cannot ask the window manager for**: Preview is a child area
inside LOOM's content box (§1.7), and `OSAPI_WM_CONTENT` would answer with the
sidebar and the status row in it. That is also the whole of the conditional
this module puts into shared source — three lines in `wflow.c`'s `w_grid()`
under `#ifdef W_PREVIEW`, where the caller has already written the box.

The refusal codes are **codes and not sentences**, for §10.5's own reason said
about a module: a string literal in here is a byte of a file LOOM has to read
off a floppy, and LOOM already owns every sentence it prints. `WPVE_MAGIC` 1,
`WPVE_SECT` 2, `WPVE_CARD` 3, `WPVE_PANE` 4.

**The stamp is RETIRED with the file**, for §1.2.2's reason: it was four
words (magic, ABI, image size, bss size) against a stale pair of files, and a
part has no pair. The header keeps all four words; the Makefile reads the
last two of them to build the part.

**The refusal** is one sentence in the status row, and `op_fetch`'s toast is
the reason (§10.3):

> `LOOM could not load its preview module.`

`make weavedisk` and `make loomdisk` carry it inside `LOOM.O88`, and SPEC.md
§19.10's `LOOM/` folder is one file of program for the same reason.

**What it costs, counted.** **11,348 bytes of image + 5,234 of bss =
16,582, one 17KB claim** (21KB when the module landed), taken the first time
the pane is opened and held until the instance closes. LOOM's resident image
pays only for the seam and the one sentence; the fetch is the standard's
(§1.2.5).

**The bridge is GATED, as a package's is.** `apps/cc/os88thunk.asm` is
included AFTER the compiled C with `CC_THUNK_GATED` defined (SPEC.md §73.9.1),
so the module assembles only the thunks its C names. Included before the C,
as it first was, every gate opened: the whole bridge plus thirty bytes of
window, file and worker state the module can never reach - 2,060 bytes of
image and the claim's two KB.

**The disks carry it PACKED, inside `LOOM.O88`** - part 0 is `OP_COMP`,
16,582 bytes expanded from 7,764 (the image's own 11,348 is most of that; the
bss is free), expanded by `op_fetch` onto its own claim's base (SPEC.md
§20.12.7.4). It was a `'CZ'` file beside the package, 7,745 bytes, until
§1.2.5.

#### 1.2.5 The modules are PARTS of the two packages, and the folder rule went with them

**Both packages carry their second segments inside their own `.O88`**
(SPEC.md §20.12, §73.14.2), so a Weave disk shows a user one file per
program where it showed three:

| package | part 0 | part 1 |
|---|---|---|
| `WEAVE.O88` | the canvas core, `OP_SEG \| OP_LAZY \| OP_COMP`, 5,087 from 3,205 | the overlay, `CC_OVL_ROW` lazy, 15,250 from 8,818 |
| `LOOM.O88` | the preview module + its bss, `OP_SEG \| OP_LAZY \| OP_COMP`, 16,582 from 7,764 | the overlay, `CC_OVL_ROW` lazy, 34,573 from 17,007 |

**Every row is LAZY, and that is decided by the table's own order as much as
by the usage.** SPEC.md §73.14.2's guidance would make an overlay used by
nearly every session EAGER, and both of these qualify - every bundle open
runs WEAVE's load path, every project open runs LOOM's. But a lazy row must
follow every eager one and `CC_OVL_ROW` must be the last, so an eager overlay
would put the canvas core and the preview module in the CARVE: 5KB claimed by
every FORM and SHEET that will never draw a sprite, and 17KB by every LOOM
that never opens Preview. Lazy overlays are what these packages always had -
WEAVE.OVL and LOOM.OVL were on-demand files - so the behaviour is unchanged,
and a table with no eager row carries none of the carve's code (SPEC.md
§20.12.9.3). `OP_NO_LAZYOK` is defined in both: neither package asks "would
it fit" before a fetch.

**Every fetch reads from HOME.** A lazy part is read out of the package's own
file by NAME, and a name resolves in the folder the instance stands in
(SPEC.md §19.2.1). The overlay's fetch is `cc_ovneed`'s home bracket
(§73.14.2); the canvas core's and the preview module's is the same bracket
in `apps/weave/wfetch.inc`, reading the same two words `cc_ovinit` banked at
launch.

**And that dissolves §11.2's folder rule.** The rule was that a document had
to sit beside the WHOLE program that opened it, because the overlay and the
sidecars were files resolved in the DOCUMENT's folder after a double-click -
so `LOOM/` carried a second copy of `WEAVE.O88`, `WEAVE.OVL` and `WEAVE.WSM`
for the bundles Pack writes there. Now nothing either package reads is
resolved in the document's folder, and a `.WAB` double-clicked in `LOOM/`
finds `WEAVE.O88` in `WEAVE/` through the volume's `ASSOC.DAT`, whose row
names the folder (SPEC.md §54.7.1) and which §54.4.2's sweep reads on every
volume it asks. The second copy is gone.

**Measured** (this tree; disks off `make weavedisk loomdisk`):

| | before | after |
|---|---:|---:|
| `WEAVE.O88` image + bss | 42,418 + 9,196 | 43,324 + 9,296 |
| `LOOM.O88` image + bss | 42,172 + 4,934 | 42,960 + 5,034 |
| the runtime on a disk | `WEAVE.O88` 28,868 + `WEAVE.OVL` 8,917 + `WEAVE.WSM` 5,087 = 42,872, three files | **42,098, one file** |
| the IDE on a disk | `LOOM.O88` 26,838 + `LOOM.OVL` 17,018 + `LOOM.WPV` 7,745 = 51,601, three files | **52,847, one file** |
| `weave360.img` / `weave720.img` | 160 clusters, 22 files | **116 clusters, 15 files** |
| `weave.img` / `weave120.img` | 308 clusters, 22 files | **222 clusters, 15 files** |
| `loom360.img` / `loom720.img` | 157 clusters, 21 files | **113 clusters, 14 files** |
| `loom.img` / `loom120.img` | 303 clusters, 21 files | **217 clusters, 14 files** |

Each package is a few hundred bytes bigger resident - the standard's lazy
surface (`op_fetch`, `op_seg`, `op_read`, the toasts) and the bracket, less
the two stamps and `cc_ovneed`'s file path - and about the same on the disk,
part-padding and all. What the disks gain is the second runtime: 44 clusters
at 360KB and 720KB, 86 at 1.2MB and 1.44MB, seven files fewer.

#### 1.2.6 Every claim moves - and every copy of its base is put right at move time

The heap compacts (SPEC.md §66), and a claim nobody declares is a wall in
the middle of the arena for as long as it is held. Both packages declare
every long-lived claim they make (docs/plans/NO-PINNING-PLAN.md, item C3),
and what makes that more than one line each is that a base is rarely kept
in one place: the cores that read these claims bank their segments in their
own `.bss`, because inside a slice DS and ES ARE the claims. So each package
has ONE relocation proc, `os88_onmove` (SPEC.md §73.14.2.1, `CC_HAS_ONMOVE`),
and it rewrites every word naming `was` to `now`. **No dispatch loop,
composer or band gains an instruction**: they go on loading the same words,
which are simply right again.

**WEAVE** (`apps/weave/wload.c`'s `os88_onmove`, `apps/weave/wui.inc`'s
`w_asmmoved` table):

| claim | holders, all rewritten by the proc | movable |
|---|---|---|
| the bundle (§2.1) | `w_seg`; the WJS VM's `wvm_bseg`; the canvas core's `WSS_BSEG` (§6.10.3's state block, banked at `WSMV_BIND`); a static string descriptor's segment (`wvm_sa`/`wvm_sb`) | from the end of the open |
| the VM claim (§4.7) | `w_vmseg`; `wvm_vmseg` | from the end of the open |
| the grid claim (§5.6) | `w_gseg`; the FX VM's `wfx_gseg` | from the end of the open |
| the canvas claim (§6.10.4) | `w_cseg`; the core's `WSS_CVSEG` | from the end of the open |
| the canvas core, part 0 (§1.2.2) | `w_cmseg`; the parts row's `zkb` (`os88_part_seg`'s answer, `w_partmv`); `wcv_vec` (its CODE selector, re-derived from crt0's banked `cc_cpuf`, since a proc may not call the kernel); the core's own `WSS_MYDS`, its data segment, which `wcv_bindmod` stamps in the same call | until the worker is hired - then **pinned, bucket C**, for the rest of the instance |
| the region | `wvm_ourds`, the DS a slice hands a native - **`CC_ONMOVE_REGION`** (SPEC.md §73.14.2.1) has the region's proc call `os88_onmove` too | always (crt0 declares it; the worker is restartable, `w_chire`) |
| the overlay, part 1 | crt0's `cc_ovreloc` (§73.14.2.1) | always |
| `saveState`/`loadState`'s 8KB | - | **pinned, bucket C**: claimed, filled, written (or read) and freed inside one native |

The declarations are made ONCE, at the end of the open, after the VM claim -
not as each claim is taken - because the bundle's base has been handed to
the VM and to the canvas core by then, and a claim declared before the next
one is taken could move under the very calls that copy it. A refused VM
claim frees everything (`w_free`), so `w_vmseg` is the test.

Three places needed more than a declaration:

- **The native bridge re-reads, it does not pop.** `wvm_nat` used to push the
  slice's DS (the VM claim) and ES (the bundle) across `wvm_native` and pop
  them after. A native may claim - `alert()` makes a window, `saveState()`
  takes 8KB and writes a file - and a claim may compact, so the two come
  back from `[cs:wvm_vmseg]` and `[cs:wvm_bseg]` instead. Per native call,
  never per op, and no dearer than the two pops.
- **The canvas core is pinned BEFORE the worker is spawned.** The worker
  parks inside it - `OSAPI_TASK_ALIVE`'s return address is a CS of the core
  and its DS is the core - and a DATA claim's move does not restart a worker
  the way the region's does (SPEC.md §66.6.2). It is the one claim here the
  program is executing in for good, which is the owner's bucket C. A spawn
  the kernel refuses declares it movable again.
- **The worker READS two moved claims every frame and it is safe.** It parks
  only at `OSAPI_TASK_ALIVE` (the package does not declare
  `os88_mem_parksafe`), past `wsm_doframe`, holding nothing derived: every
  frame begins `mov es, [wsm_cvseg]` and the sprite reads take `[wsm_bseg]`,
  and those are the two words the proc rewrites in the core's state block.
  While it RUNS the kernel pins the instance's claims itself
  (`inst_seg_parked`), and a compaction parks it first.

**LOOM** (`apps/loom/lmprev.c`'s `os88_onmove`):

| claim | holders | movable |
|---|---|---|
| the source claim (§11.4, 29KB) | `lm_srcseg` - a slot is an OFFSET (`lm_soff`), the glass shadow too | from the end of the project open; **pinned across each save's write** (`lm_save`, SPEC.md §66.3 rule 5) and declared again after |
| Preview's output and scratch claims (62KB + 50KB) | `lm_outseg`, `lm_workseg`; `WPVV_PAINT` is handed `lm_outseg` afresh on every paint and the module keeps nothing past the call | while the Preview pane is up - they are held across callbacks only there |
| Pack's same two claims | - | **pinned, bucket C**: claimed, filled, written and freed inside one command |
| the preview module, part 0 (§1.2.4) | `lm_pvseg`; the row's `zkb`; `lpv_vec` | from its fetch: it runs only inside `lpv_call`, which claims nothing, and re-banks the caller's DS at every entry |
| the overlay, part 1 | crt0's `cc_ovreloc` | always |

**What it cost** (this tree, `make weave loom`): `WEAVE.O88` image 43,794 ->
44,044 resident (+250: the proc, the asm table, the thunk, the C SDK's
`cc_onmove`), overlay +108, bss +0; `LOOM.O88` image 42,092 -> 42,316
(+224), overlay +14, bss +0; neither module changed. No kernel byte.

**What it changes on the floor machine** (§1.4): on a 256KB XT the second
WEAVE's REGION now fits - the first instance's claims are packed out of its
way - and the second launch refuses one step later, in its own window, for
want of its overlay. `weaveone` asserts either shape.

**The gates** are `soak -k weavemove -k loommove` (`tests/weavemove.py`),
c64move's layout on MartyPC: every claim declared, moved, every word live and
every COPY agreeing with its word, the bytes intact (the bundle claim IS the
`.WAB`, LOOM's output claim IS the packed `PONG.WAB`), both windows and the
Preview pane redrawing the same; then PONG is served through the moved words
and a second pass moves its bundle UNDER THE RUNNING WORKER, and LOOM saves
out of the moved source claim. Red with either `os88_onmove` emptied, and -
the finding - red with `CC_ONMOVE_REGION` taken out: the region was movable
before this and `wvm_ourds` went stale on its first move.

---

### 1.3 The languages, and where compilation lives

| language | what it writes | compiled to |
|---|---|---|
| **WML** (§3) | the UI: elements, attributes, events, style | UISTREAM + PROPS + ATOMS sections |
| **WJS** (§4) | event handlers: a small, C-like statement subset of JS | CODE section bytecode |
| **FX** (§5) | spreadsheet formulas in `<grid>` cells | FXCODE section RPN |

All three compile at pack time — host-side in `weavesim --pack`, on-machine
in `LOOM.OVL` — and the two packers must produce **byte-identical** output
(§11). The runtime never sees a line of source; a bundle that carries its
source (the SOURCE section, §2.13) carries it for re-editing, not for
execution.

### 1.4 The instance model, with the arithmetic

**Instance-per-app.** Every open Weave app is a full WEAVE instance —
its own copy of image+bss in its own segment, which is the platform's grain
(SPEC.md §20.1) — plus its claims. The rejected alternative (one instance
hosting several apps) would need document-passing into a running instance,
which `OSAPI_ARG_FILE`'s read-and-clear contract cannot do (SPEC.md §54.5:
each double-click opens a new instance by construction), would serialize
every app through one VM and one event ring, and would let one runaway
script take down every open app.

The accepted cost, priced. One typical instance:

| piece | KB |
|---|---|
| WEAVE package region (image+bss, §1.2: 52,620 bytes) | ~52 |
| bundle claim (§2.1; typical 1–24, cap 62) | 1–24 |
| VM claim (§4.7; default 16, cap 32) | 16 |
| grid claim (§5.6; only with a `<grid>`) | 0–26 |
| canvas claim (§6.10.4; only with a `<canvas>`) | 0–8 |
| the canvas core's claim (§1.2.2, part 0; only with a `<canvas>`) | 0–5 |
| **typical instance total** | **~80–130** |

The overlay's own claim (§1.2.1, part 1) is one more once anything has opened, and
a transient 8KB claim exists only during `saveState`/`loadState` staging
(§8.3). **Seven claim records at peak against the 8-per-owner cap
(SPEC.md §50.2) — one spare.** The peak needs a bundle that declares BOTH a
`<grid>` and a `<canvas>` and then calls `saveState` from a handler; the
demo shapes each declare one. A feature that wants an eighth claim has to
take one back first, and the obvious candidate is the transient — §8.3 could
stage through the VM claim's own scratch at the cost of a bound on state
size.

**LOOM's own ladder is separate and shorter.** The IDE holds the sources
claim, its overlay's (SPEC.md §73.14.2, part 1) and — from the first time
Preview is opened — the preview module's 17KB (§1.2.4, part 0). Pack adds §11.4's two transients, the
62KB output claim and the 50KB scratch, and Preview keeps the first of those
while the pane is up. Five claim records at peak against the eight:

| piece | KB |
|---|---|
| LOOM package region (image+bss, §1.2: 47,994 bytes) | ~47 |
| its overlay (part 1, on demand) | ~34 |
| the preview module (§1.2.4, part 0; only once Preview has been opened) | 0–17 |
| the sources claim (`LM_CLAIMKB`, `apps/loom/loom.c`) | 29 |
| Pack's two transients (§11.4), while Pack or Preview runs | 0–112 |

which is why §11.4's floor machine for LOOM is the 640KB XT `vm/xt-weave`
and not §1.4's 256KB one: a machine that runs bundles is not necessarily a
machine that builds them.

Against the machine ladder — heap figures are `tools/kernsize.py`'s, the
authority per docs/KERNEL-MEMORY.md:

- **640KB machine, ~524KB heap:** four to five typical Weave apps open at
  once, or two plus Loom. Loom + one WEAVE + Finder leaves ~250KB spare.
- **256KB XT, ~140.5KB heap:** exactly **ONE** Weave app at a time. A full
  spreadsheet instance (~110KB) fits with ~30KB slack; the second launch
  refuses **before any I/O** — and until §1.2.6 it was the **kernel's
  loader** that refused, not the runtime. A package's region is claimed by the loader
  before the package runs at all (SPEC.md §20.1, §21), WEAVE's is ~60KB, and
  with one instance up there is not that much left — so `loader_run` answers
  `LD_ENOMEM` and the Finder says `Out of memory` in the Disk window's status
  row and in a toast (SPEC.md §22.9, §59). §10.1's sentence is what a
  **single** instance sees when its own bundle, VM, grid and canvas asks do
  not fit, which a 256KB machine reaches with one large bundle rather than
  with two small ones. **Since §1.2.6 the second REGION fits**: the first
  instance's claims move, so the compactor packs them under the ceiling and
  the loader gets its ~53KB run; what the second instance then cannot have is
  its own overlay (~15KB), `op_fetch` toasts `Not enough memory`, and its
  window carries §10.3's `WEAVE could not load its overlay; no bundle can
  open.` with no bundle, VM or grid claimed. Still one Weave APP at a time,
  still before any bundle I/O - the refusal has moved back from the loader
  to the runtime. `tests/weaveone.py` (§12.3) accepts either shape - the
  loader's (`[ld_status]` = 5, no second window) or the runtime's (one
  window, `W_ST_ERR`, no VM claim) - says which, and asserts the first app is
  still running, on a 256KB MartyPC; `make xt-weave-256` is the same machine
  on 86Box, to look at.
- **128KB machine, kern_small, ~22KB heap:** WEAVE refuses at launch with
  the arithmetic. kern_small also refuses `GFX_BLIT1`, `WM_TIMER` and
  `WM_ONDRAG` by CF=1, so the floor machine for the family is **256KB**.

### 1.5 The launch story

**No launch API exists and none is invented.** No `OSAPI_*` slot launches a
package; `loader_run`/`ld_run_name` are kernel-internal,
reachable only from a Finder click, the dock, or the association sweep. The
family therefore launches the Frotz way, unmodified:

1. **Double-click a `.WAB`.** WEAVE declares the extension in its 16-byte
   `OS88_ASSOC16` header block (SPEC.md §54.6), harvested on the mount's
   first-sector read, so the association works on first sight with no prior
   run. The entry proc banks `OSAPI_ARG_FILE`'s name + DX + BL (read-and-
   clear, SPEC.md §54.5 — and reloads BX, SPEC.md §54.8's documented trap),
   and the first `W_PAINT` spends the banked locator: `GOTO` → `FIND` (size
   from the snapshot) → refuse-or-`READ`, sharing one load path with the
   File → Open dialog route. `apps/frotz`'s `zi_openpend` is the template,
   copied line by line, because SPEC.md §54.8's three traps each shipped
   broken once.
2. **Loom registers `.WML` and `.WJS`** the same way, so double-clicking a
   source opens the IDE.
3. **WEAVE launched empty shows §1.6's placeholder card** — "launch" is an
   internal function of the runtime, not a kernel surface.

A kernel launch-by-name slot is recorded in docs/plans/completed/WEAVE-PLAN.md as an
explicitly **deferred owner conversation** with the budget arithmetic
attached (kern_small at 0 bytes spare, kern_big at 512) — an upgrade path,
never a dependency.

### 1.6 The Deck

WEAVE started with no `ARG_FILE` (dock click, Finder click on the package)
puts up a **placeholder card** (`w_paint_deck`, `apps/weave/weave.c`):

> `WEAVE - no bundle open.`
> `Bundle > Open Bundle... opens a .WAB, and a double-click on one`
> `opens it directly (the extension is declared in the header).`

**The launcher this section was written for is NOT BUILT**: a window listing
the `.WAB` files in the instance's current directory plus the recents kept in
`SYSTEM/APPDATA/` (SPEC.md §19.9's bank/GOTO/act/GOTO-back idiom), one row
per bundle with its 16×16 icon (the ICON section, §2.12) and its header name,
selecting a row loading it through §1.5's one load path. It is listed in
§13.2. Until it lands, `Bundle → Open Bundle...` and a double-click are the two
routes into a bundle, and the ICON section is validated (§10.4) and drawn by
nothing.

### 1.7 The edit–run loop

Pack (`^P` in Loom, §11) → click the open WEAVE window → **`^R` Reload**.
`File → Reload` re-reads the current bundle from disk into a fresh claim,
re-runs the flow walk, restarts the VM; the app's `.SAV` file (§8.3) is
untouched. Two keystrokes and a click per iteration, zero kernel bytes.
Only the first-ever run of a new bundle takes a Finder double-click.

**The keystroke is `Ctrl-R`, written `^R`, and it is not a menu
accelerator.** There is no command key on this machine, and no `OSAPI_*`
slot binds a key to a menu item — `OSAPI_MENU_SET` (SPEC.md §12.2) draws and
tracks a bar and nothing else. A package that wants a shortcut reads it in
its own `W_ONKEY`, and the item's label says so, which is Note Pad's
convention verbatim (`Open...  ^O`, `Replace...  ^R`). So WEAVE's menu
carries `Reload  ^R` and `os88_onkey` acts on **ASCII 0x12** — a control
character, which `apps/os88line.inc` hands back to its caller rather than
inserting (`os88line_key`'s `.ctrl` arm), so the shortcut and a focused
`<input>` cannot fight over it. A bare letter would be eaten by the first
field on the card.

Loom additionally offers **Preview**: the compiled UI stream rendered in a
child area by the SAME shared source WEAVE paints with (§1.7.1); no bytecode
runs, and LOOM's status row says
`Preview: layout and controls only - Weave runs the app` (LOOM has no Run
command of its own: Pack writes the `.WAB` and WEAVE runs it, and the line
once said `Run runs the app` and named a command that is not there). **The pane draws
and does not arm**: arming a control needs `apps/weave/wact.c`'s
press/release pair and the field pool underneath it, and firing it needs the
event ring, which is the VM's — and a Preview is defined as the thing that
does not run one. The gesture is listed in §13.2 with what it would cost.

#### 1.7.1 What Preview is

The pane packs the project into the transient output claim, keeps the claim
while it is up, gives it back on the way out, refuses with §10.5's sentence
and jumps the caret to the offending line — and then draws the card, with the
flow walk of §7 and the component painter of §6.

**It draws with WEAVE's own code and not with a copy of it.** A Preview that
drew a *different* picture from the runtime's would be worse than one that
draws none, because the whole point of the pane is to answer "what will this
look like" before `^R`. So `apps/loom/lmpvmod.c` `#include`s
`apps/weave/wflow.c` and `apps/weave/wpaint.c` verbatim and
`apps/loom/lmpvmod.asm` `%include`s `apps/weave/wdraw.inc`, and the three
compile into `LOOM.WPV` (§1.2.4). The one conditional this puts into shared
source is three lines in `wflow.c`'s `w_grid()` under `#ifdef W_PREVIEW`,
because the box a Preview lays out in is a pane inside a window and not a
window's content area.

**What the pane does NOT draw, stated here rather than discovered by somebody
who opens it with SHEET or PONG loaded.** A `<grid>` and a `<canvas>` are
drawn as their **frame** — `wd_box()` at the rect the shared walk computed,
the same core `<box>` draws with (§6.3) — and nothing inside it. Neither
component's body is a layout fact: a grid's picture is §6.9.1's band composer
over a cell store (a claim of its own, filled by §5.5's recalculation), and a
canvas's is §6.10.2's sprite compositor inside `WEAVE.WSM`, on a worker task,
over a canvas claim of its own. What a preview owes the author about those
two components is *where* they are and *how big*, which is the frame.
**The oracle draws exactly this**: `weavesim --render --preview` frames a
grid and a canvas and draws nothing inside them, and `tests/weaveprev.py`
diffs the pane against it.

**What Preview costs on the target, counted.** It is a card's first paint and
§14 prices one: ~1.41 s fully lettered on CGA, ~2.62 s on VGA, ~2.88 s on
Hercules. It happens once per toggle, because Preview is a MENU COMMAND —
the pane is not the editor and nothing repaints it per keystroke. On the
first toggle of an instance it also costs one 17KB claim and one floppy read
for the module, ~400 ms of `int 13h` on the target, spent on the UI task and
deliberately outside the gfx lock.

#### 1.7.2 LOOM promises the raise cache

LOOM's class carries `OS88_WF_SAVEU` (SPEC.md §11.96.1): its content does not
change while it is not drawing. Nothing in it moves by itself. There is no
worker or timer (the caret is static, `apps/loom/loom.asm` says why), and no
`W_ONWAKE`; the launch document is spent in the first `W_PAINT`, which no
cache can stand in for. Every editing callback reaches a FRONT window, and
the Standard File dialog is modal. **The one answer that can arrive while
LOOM is covered is the close alert's**, because `os88ui_ask` is not modal
(SPEC.md §75.3.1). So `lm_alertdone()`'s Save arm raises the window
(`os88_wm_front`) before it saves. A failed save repaints the sidebar and
writes its sentence on the status row, and drawn under another window that
would both paint over it and leave the cache a picture of the rows before
the save. Cancel draws nothing new and Discard closes.

**It is NOT `WF_1BPP`** (SPEC.md §11.96.17). `os88ui`'s greyed controls and
the Preview pane's WEAVE painter put colour 8 on a VGA, so the claim would be
false. Without it, the window's standard rect (the whole desktop band) needs
a four-plane cache of ~130KB on a VGA, past `wm_su_kb`'s 64,512, and the
cache is refused. The promise therefore pays on Hercules and CGA, where the
content is one plane of ~11-26KB, and is a harmless refusal on VGA and EGA.

---

## 2. The .WAB bundle

### 2.1 The rules that shape the format

- **One packed 8.3 file** (`MYAPP.WAB`), read whole into a single heap claim
  (movable once the open has finished, §1.2.6). A claim base is KB-aligned, so SPEC.md §2.1.1's 512-alignment
  rule for the read is met by construction.
- **Size-refused BEFORE any disk I/O**: the directory-entry size, plus the
  header-declared claim asks (§2.2), against `OSAPI_MEM_AVAIL` — the Frotz
  rule (SPEC.md §61.4). Which is exactly why the format is **never
  compressed**: the directory size must stand for the resident requirement,
  or the refusal cannot happen before the read.
- **Hard cap 62KB — total size ≤ 0xF800 (63,488 bytes)** — so every
  internal offset is a 16-bit word within one segment. The browser's own
  arithmetic ceiling (SPEC.md §71), inherited deliberately.
- **Every section 16-byte aligned** (file offset a multiple of 16), so a
  section can be addressed as `segment:0` from the claim's base paragraph —
  the `.PIX` precedent. Padding bytes between sections are `0x00`.
- **Little-endian words and dwords throughout.**
- The bundle is **read-only at run time**. Mutable state lives in the VM
  claim, the grid claim, and the `.SAV` file — never written back into the
  bundle.
- Every byte read off the disk is hostile (SPEC.md §19): the runtime
  validates §2.2–§2.3 before believing an offset, and refuses a malformed
  bundle with §10.4's sentence.

### 2.2 The 32-byte header

| offset | size | field | contents |
|---|---|---|---|
| +0 | 4 | magic | `'W','A','B',0x1A` |
| +4 | 2 | version | format version, **1**. Any other value refuses (§10.4) |
| +6 | 2 | total size | file size in bytes, ≤ 0xF800. Checked against the actual directory size and the actual read |
| +8 | 2 | flags | §2.2.1 |
| +10 | 1 | vm KB | VM claim ask, 16–32 (§4.7) |
| +11 | 1 | grid KB | grid claim ask, 0 or 8–26 (§5.6) |
| +12 | 1 | section count | **5–9**, one row per section present. Five is the floor and not one: §2.4 makes UISTREAM, PROPS, CODE and ATOMS mandatory in every bundle and ICON always present, so those five rows are named by the format itself and a bundle carrying fewer refuses (§10.4) |
| +13 | 1 | entry card | card index (1-based) shown at open |
| +14 | 1 | canvas KB | canvas claim ask, 0 or 2–8; the derivation is pinned in §6.10.4 |
| +15 | 1 | reserved | 0 |
| +16 | 16 | app name | 15 characters + NUL, space-padded before the NUL is **not** allowed: unused bytes after the NUL are 0x00 |

The header ends at +32 exactly; `weavesim --selfcheck` asserts that the
fields sum to 32.

The three claim-KB bytes exist so the **whole** memory refusal is
computable from the directory entry plus the first sector: ask =
`ceil(filesize/1024) + vmKB + gridKB + canvasKB`. §10.1 gives the sentence.

#### 2.2.1 The flags word

| bit | name | meaning |
|---|---|---|
| 0 | `WABF_GRID` | the app declares a `<grid>`; grid KB byte must be non-zero |
| 1 | `WABF_CANVAS` | the app declares a `<canvas>`; needs `GFX_BLIT1` — refused on kern_small (§10.2) |
| 2 | `WABF_TIMER` | exactly three causes, any one of which sets it: CODE calls `timer()`, the app declares an `<input>`, or the app declares a `<grid>` — a grid's formula bar is a library-wired `input` (§6.9), so a grid blinks a caret too. On kern_small the caret degrades to static and `timer()` refuses (§8.2) |
| 3 | `WABF_STATE` | the app calls `saveState`/`loadState` |
| 4 | `WABF_SOURCE` | a SOURCE section is present |
| 5–15 | — | 0. A set unknown bit refuses the bundle (§10.4) |

Flags are computed by the packer, never hand-set. At load they are checked
against machine capabilities **by testing the fact** — the slot's CF answer,
not a guess about machine size (SPEC.md §47: grey a fact).

### 2.3 The section table

Immediately after the header at +32: `section count` rows of **8 bytes**:

| offset | size | field |
|---|---|---|
| +0 | 1 | type (§2.4) |
| +1 | 1 | 0 |
| +2 | 2 | section offset from file start; multiple of 16 |
| +4 | 2 | section length in bytes (unpadded) |
| +6 | 2 | extra — per-type meaning (§2.4), else 0 |

Rows are sorted by ascending type, one row per type at most. The first
section begins at `align16(32 + 8×count)`; each subsequent section begins at
`align16(previous offset + previous length)`. The file **ends at the last
section's unpadded end**: §2.2's total size equals the last section's
offset + length exactly, and no tail padding follows it — the 16-byte
padding exists only *between* sections. The reader must bounds-check
every `offset + length ≤ total size`.

### 2.4 The nine section types

| type | name | contents | extra word |
|---|---|---|---|
| 1 | UISTREAM | the compiled display list: cards and component records (§2.5) | record count |
| 2 | PROPS | per-component property blocks (§2.6) | offset of the app block within PROPS |
| 3 | CODE | WVM bytecode + function table (§2.8) | 0 |
| 4 | ATOMS | the interned string pool (§2.7) | 0 |
| 5 | FXCODE | compiled formula RPN (§2.9) | formula count |
| 6 | CELLS | initial grid values (§2.10) | cell record count |
| 7 | SPRITES | pre-rendered 1bpp sprite images + AND masks (§2.11) | sprite count |
| 8 | ICON | 64 bytes, 16×16 1bpp (§2.12) | 0 |
| 9 | SOURCE | optional: the WML/WJS text for round-trip re-editing (§2.13) | WML length in bytes |

UISTREAM, PROPS, CODE and ATOMS are mandatory in every bundle (an app with
no script still gets an empty-function-table CODE section and its label
atoms). FXCODE and CELLS appear iff `WABF_GRID`; SPRITES iff any `<sprite>`;
ICON always (the packer supplies a default icon when the project has none);
SOURCE iff packed with source carriage on (off by default — §2.13).

### 2.5 UISTREAM — the compiled display list

A sequence of **10-byte records**; `length = 10 × record count`. Positions
are **never** in the stream — the three adapters have different cell grids,
so geometry is computed by the flow walk (§7) at open and at resize.

Record kinds, selected by the first byte:

**`REC_END` (0x00)** — the final record; bytes +1..+9 are 0. Exactly one,
last.

**`REC_CARD` (0x01)** — starts a card:

| offset | size | field |
|---|---|---|
| +0 | 1 | 0x01 |
| +1 | 1 | card index, 1-based, assigned in document order, ≤ 8 |
| +2 | 6 | 0 |
| +8 | 2 | prop block offset in PROPS, or 0xFFFF (none — v1 cards carry no props) |

**`REC_COMP` (0x02)** — a component:

| offset | size | field |
|---|---|---|
| +0 | 1 | 0x02 |
| +1 | 1 | comp_id: 1–250, unique across the bundle, assigned in document order. 0 names the app itself (§2.6) |
| +2 | 1 | ctype (§2.5.1) |
| +3 | 1 | w in cells (0 = natural, §7.3) |
| +4 | 1 | h in rows of 8 px (0 = natural) |
| +5 | 1 | style byte (§2.5.2) |
| +6 | 1 | cflags (§2.5.3) |
| +7 | 1 | 0 |
| +8 | 2 | prop block offset in PROPS, or 0xFFFF |

Components follow their card's `REC_CARD`. A `<sprite>` record follows its
`<canvas>` record directly (sprites are not flow components; the walk skips
them, §7.2). Menus and items never appear in UISTREAM — they compile into
the app block (§2.6.2).

A `<canvas>`'s record carries its pixel size already divided down to the
cell grid — `w/8` at +3 and `ceil(h/8)` at +4, never 0, since both
attributes are required (§3.3). A `<sprite>`'s record carries 0/0; its
geometry lives in SPRITES (§2.11).

#### 2.5.1 ctype — the component type codes

| code | element | | code | element |
|---|---|---|---|---|
| 0x01 | `label` | | 0x08 | `check` |
| 0x02 | `text` | | 0x09 | `radio` |
| 0x03 | `rule` | | 0x0A | `input` |
| 0x04 | `box` | | 0x0B | `list` |
| 0x05 | `spacer` | | 0x0C | `grid` |
| 0x06 | `meter` | | 0x0D | `canvas` |
| 0x07 | `button` | | 0x0E | `sprite` |

Codes 0x0F+ are unassigned; a reader refuses them (§10.4). `app`, `card`,
`menu`, `item` and `script` have no ctype — they compile to other
structures.

#### 2.5.2 The style byte

| bits | field | values |
|---|---|---|
| 0 | BOLD | glyphs doubled-struck one pixel right (§6.2) |
| 1 | INVERT | ink and paper swapped for the component's cells |
| 2–3 | ALIGN | 0 left, 1 center, 2 right; 3 refused by the packer |
| 4–7 | — | 0; a set bit refuses at load |

This byte is the **whole** style vocabulary. No colors — two of three
adapters are 1bpp and half-honoured color pairs made invisible text twice
in this tree (docs/plans/completed/BROWSER-PLAN.md §2.2.1). The packer rejects anything
else by name (§3.5, §10.5).

#### 2.5.3 The cflags byte

| bit | name | meaning |
|---|---|---|
| 0 | `CF_BREAK` | start a new layout row before this component (§7.2) |
| 1 | `CF_HIDDEN` | hidden at open (`hidden` attribute) |
| 2 | `CF_DISABLED` | disabled at open; painted through the SPEC.md §47 pen |
| 3–7 | — | 0 |

### 2.6 PROPS — property blocks

A heap of **4-byte property records**, grouped into blocks. A block is a
run of records terminated by a record of four zero bytes. UISTREAM records
and the section table's extra word point at block starts (byte offsets from
the PROPS section start; blocks need no alignment).

| offset | size | field |
|---|---|---|
| +0 | 1 | name: an atom id (§2.7) — a property or event name. 0 terminates the block |
| +1 | 1 | kind: 0 `PK_INT`, 1 `PK_ATOM`, 2 `PK_BLOB`, 3 `PK_FUNC`, 4 `PK_SPRITE` |
| +2 | 2 | value: a signed word (`PK_INT`); an atom id in the low byte (`PK_ATOM`); a byte offset into PROPS (`PK_BLOB`); a function index (`PK_FUNC`); a SPRITES index (`PK_SPRITE`) |

Records inside a block are sorted by ascending name atom id; a name appears
at most once per block. Which names are legal on which component is §3.3's
table; a reader treats an unknown pairing as a malformed bundle (§10.4).
Event bindings are ordinary records: name = the event atom, kind =
`PK_FUNC`, value = the handler's function index.

#### 2.6.1 Well-known blob: list items

A `<list>`'s items compile to a blob: `+0` count byte (≤ 64), then count
atom-id bytes, one per item, in document order. The list's prop block
carries `ITEMS` (§2.7.1) as `PK_BLOB` pointing at it.

#### 2.6.2 The app block

The PROPS section's extra word names one block for **comp_id 0, the app**.
It may carry `CARD` (`PK_INT`, mirror of the header's entry card),
`MENUS` (`PK_BLOB`), and `start` (`PK_FUNC`): when any WJS global carries
an initializer other than int 0, the packer synthesizes a module-init
function — appended as the **last** function-table entry, its body the
initializer stores in declaration order ending `PUSHN`/`RET` — and names
it here under atom 40; the runtime runs it once at VM start, before the
first event, and §4.7's "zeroed, then initializers applied" happens by
exactly this carriage. Nothing else may appear in the app block. The
MENUS blob:

```
+0  menu count (1..5 — MENU_APPMAX is the kernel's own bound, SPEC.md §12.2)
per menu:
  +0  title atom id
  +1  item count (1..8)
  per item, 2 bytes:
    +0  label atom id
    +1  oncommand function index, or 0xFF for none (item present, inert)
```

### 2.7 ATOMS — the interned string pool

Every name and string literal in the bundle is an **atom**: a byte-sized id,
so `GETP`/`SETP`/`CALLM` carry one byte and the runtime never compares a
string at event time.

- **Atom ids 1–63 are well-known** (§2.7.1): pinned here, known to every
  implementation, **not stored in the pool**.
- **Atom ids 64–250 are app atoms**: the bundle's own strings, stored in the
  pool. Pool row *i* (0-based) is atom id `64 + i`.
- Atom 0 means "none". Ids 251–255 are reserved. A bundle needing more than
  187 app atoms is refused at pack with §10.5's sentence.

Section layout:

```
+0  count word          (app atoms, 0..187)
+2  count offset words  (byte offsets from the ATOMS section start)
then, per atom, at its offset:
  +0  length byte L (1..255)
  +1  L bytes, folded to ASCII 0x20..0x7E (§3.1's fold)
  +1+L  NUL
```

Offsets ascend in id order and strings are packed without gaps: atom 64
begins at `2 + 2×count`, and each next atom at the previous NUL + 1. Two
identical strings intern to ONE atom (the packer's interning rule, §2.14).
A string literal that happens to spell a well-known name still interns as
an **app** atom: ids 1–63 have no string table in the runtime, so a pooled
copy is the only way the literal's bytes exist at run time — every `PUSHA`
operand is therefore 64–250, never a well-known id.

#### 2.7.1 The well-known atom table

Pinned. Property atoms:

| id | name | | id | name | | id | name |
|---|---|---|---|---|---|---|---|
| 1 | `text` | | 9 | `vx` | | 17 | `sel` |
| 2 | `value` | | 10 | `vy` | | 18 | `editing` |
| 3 | `label` | | 11 | `frame` | | 19 | `group` |
| 4 | `enabled` | | 12 | `shown` | | 20 | `card` |
| 5 | `checked` | | 13 | `min` | | 21 | `selrow` |
| 6 | `hidden` | | 14 | `max` | | 22 | `selcol` |
| 7 | `x` | | 15 | `rows` | | 23 | `walls` |
| 8 | `y` | | 16 | `cols` | | 24 | `tick` |

...and the canvas palette's three (§6.10.7), **added rather than
renumbered** — ids 1–63 are pinned and a bundle packed before them is
byte-identical after them:

| id | name | on | |
|---|---|---|---|
| 25 | `color` | `sprite` | the sprite's ink, 0–15 |
| 26 | `ink` | `canvas` | the default sprite ink, 0–15 |
| 27 | `paper` | `canvas` | the canvas background, 0–15 |

Method atoms:

| id | name | | id | name |
|---|---|---|---|---|
| 32 | `cell` | | 37 | `go` |
| 33 | `setCell` | | 38 | `set` |
| 34 | `recalc` | | 39 | `get` |
| 35 | `select` | | 40 | `start` |
| 36 | `stop` | | 41 | `clear` |

Event atoms:

| id | name | | id | name |
|---|---|---|---|---|
| 48 | `onclick` | | 54 | `oncollide` |
| 49 | `onchange` | | 55 | `onwall` |
| 50 | `onkey` | | 56 | `onscore` |
| 51 | `onselect` | | 57 | `ontick` |
| 52 | `onedit` | | 58 | `oncommand` |
| 53 | `oncalc` | | 59 | `ontimer` (internal: `timer()` firing, never written in WML) |
| | | | 60 | `onalert` (internal: alert button, never written in WML) |

Structural atoms: 61 `ITEMS` (the list-items blob name, §2.6.1), 62 `MENUS`
(§2.6.2), 63 reserved. Ids 28–31 and 42–47 are unassigned and reserved.

### 2.8 CODE — bytecode and the function table

```
+0  function count byte F (0..128)
+1  globals count byte  G (0..128)
+2  function table, F rows of 4 bytes:
      +0  code offset word (from the CODE section start)
      +2  nargs byte   (0..8)
      +3  nlocals byte (nargs..16; args are locals 0..nargs-1)
then bytecode, each function a contiguous run ending in RET or HALT
```

Function indices are assignment order = definition order in the `.WJS`
source (the synthesized module-init function, when one exists, is last —
§2.6.2). Global indices are declaration order. The bytecode itself is §4.5.

The bytecode is **packed**: function 0's code begins at `2 + 4F`, and
every next function begins where the previous ended — no gaps, no padding
(§2.14 rule 6 leaves a packer nothing to vary). A scriptless bundle
(F = 0) still carries the section: its body is **exactly one `HALT`
byte** — the guard §4.5 names — so the section length is exactly 3.

### 2.9 FXCODE — compiled formulas

```
+0  formula count word N
+2  N offset words (from the FXCODE section start)
then N RPN streams (§5.3), each terminated by FEND
```

CELLS records reference formulas by index into this table.

### 2.10 CELLS — initial grid values

Fixed **8-byte records**, count = length/8, sorted row-major
(row, then column), only non-empty cells present:

| offset | size | field |
|---|---|---|
| +0 | 1 | row, 0-based (0..255) |
| +1 | 1 | col, 0-based (0..25) |
| +2 | 1 | kind: 1 number, 2 atom string, 3 formula |
| +3 | 1 | 0 |
| +4 | 4 | payload: a 16.16 dword (kind 1); an atom id in the low word (kind 2); a formula index in the low word (kind 3) |

### 2.11 SPRITES — pre-rendered images and masks

Sprite transparency is resolved **in RAM** at composition time — no masked
gfx blit exists on this machine (`GFX_BLIT1`/`GFX_BLIT4` are opaque) — so
every image ships beside its pre-built AND mask, both rendered at pack time
in **final screen polarity** (1 = ink), widths multiples of 8.

```
+0  sprite count byte S (1..16)
+1  0
+2  S descriptors of 8 bytes:
      +0  w_bytes byte   (width in bytes; width px = 8 × w_bytes; 1..8)
      +1  h_px byte      (1..64)
      +2  frames byte    (1..8)
      +3  0
      +4  data offset word (from the SPRITES section start)
      +6  0
then image data, in descriptor order:
  per frame: h_px × w_bytes bytes of image (OR pattern),
             then h_px × w_bytes bytes of AND mask
```

Composition rule, normative: `screen_byte = (screen_byte AND mask_byte) OR
image_byte`, per band byte in the canvas's RAM buffer. A mask bit of 0
keeps the background; the packer derives the mask as NOT(coverage) from the
`.WSP` art (§3.6).

### 2.12 ICON — 64 bytes

A 16×16 1bpp icon, 4 bytes per row, top to bottom, MSB leftmost, 1 = ink —
the same format as the package header icon (SPEC.md §21). Always present
(the packer supplies a default). It is for the Deck's rows (§1.6); until the
Deck is built the runtime validates it and draws it nowhere.

### 2.13 SOURCE — optional round-trip text

Off by default; `weavesim --pack --with-source` carries it, at the visible
cost of bundle bytes against the 62KB cap. Layout: the WML text, then the
WJS text, both folded and LF-terminated; the section's extra word is the WML
length, so the reader splits without a scan.

**LOOM neither writes nor reads it**: there is no with-source option in Pack
and no `File → Open` of a `.WAB`. Neither is on the byte-identity gate's path
— the option is off by default in the host packer too, so the projects §11.1
compares are compared without it. What the pair is FOR is the round trip: a
bundle somebody was given, opened, edited and packed again. It is the only
thing in §2 that no shipped code reads or writes, and it is listed in §13.2.

### 2.14 Determinism — how two packers stay byte-identical

The pack step is deterministic by rule, not by accident, because Loom's
on-machine pack must be **byte-identical** to `weavesim --pack` (§11, §12):

1. Sections are emitted in ascending type order; inter-section padding is
   0x00; no timestamps, no host paths, nothing environmental in the file.
2. `comp_id` assignment is WML document order, starting at 1. Card indices
   are document order, starting at 1.
3. Atom interning order is **first appearance** in this traversal: (a) the
   WML document in document order — element by element, attributes in
   §3.3's table order for that element, then text content; (b) the WJS
   source in token order; (c) FX formulas in CELLS order. Duplicate strings
   intern once, at their first appearance.
4. Function indices are WJS definition order; global indices declaration
   order.
5. Property records within a block sort by ascending name atom id; blocks
   are emitted in the order their owners appear (cards and components in
   UISTREAM order, then the app block last), packed back to back with no
   gaps; blobs (§2.6.1, §2.6.2) follow **all** blocks, in the order their
   referencing records were emitted. The PROPS length is exactly the sum
   of its blocks and blobs.
6. WJS compiles by §4.6's fixed templates: no optimisation, no constant
   folding, no peephole. FX compiles by §5.3's shunting-yard with the pinned
   precedence. Identical source ⇒ identical bytes, both compilers.
7. CELLS records sort row-major; SPRITES emit in `.WSP` definition order.

---

## 3. WML — the markup language

### 3.1 Syntax

WML is an XML-shaped subset, closed and small enough to parse with a
hand-written scanner:

```
document   := ws? element ws?
element    := "<" name attrs ws? ( "/>" | ">" content "</" name ">" )
attrs      := ( ws attr )*
attr       := name ( "=" '"' avalue '"' )?
content    := ( element | text | comment )*
comment    := "<!--" any-not-"-->" "-->"
name       := [A-Za-z][A-Za-z0-9]*
avalue     := any characters except '"' and control bytes
text       := any characters except "<"
ws         := one or more of space, tab, CR, LF
```

- Element and attribute names are **case-insensitive**, folded to lowercase
  by the parser. Attribute values and text content keep their case.
- A **boolean attribute** is true when present bare (`checked`) or as
  `="1"`, false when absent or `="0"`. Any other value refuses at pack.
- Entities: exactly `&lt;` `&gt;` `&amp;` `&quot;` — nothing else, and a
  bare `&` not forming one of these four is a pack error.
- All text content and attribute values are folded to **ASCII 0x20–0x7E**
  through the browser's Latin-1 fold (the table `weavesim --emit-foldtab`
  generates from `tools/htmsim.py`'s one definition, so the model and the
  8086 cannot drift). The cell font has 95 glyphs (SPEC.md §6.1); nothing
  outside them survives to a bundle.
- Whitespace in text content collapses to single spaces; leading and
  trailing whitespace of a content run is dropped.
- Numeric attribute values are unsigned decimal integers unless a row in
  §3.3 says signed.

The closing tag must match the open tag; overlap is a pack error, not a
recovery — WML is compiled, and a compiler that guesses ships a different
guess in two implementations.

### 3.2 The element inventory

**Closed.** Nineteen elements; anything else is refused at pack with a
sentence naming the element (§10.5). This is graft-level policy, not
convenience: every exclusion in §9 is enforced at pack time, so an author
discovers a platform fact at the pack step, never at run time on a slower
machine.

| element | ctype | children allowed |
|---|---|---|
| `app` | — | `card`, `menu`, `script` |
| `card` | — | any flow component |
| `label` | 0x01 | text |
| `text` | 0x02 | text |
| `rule` | 0x03 | — |
| `box` | 0x04 | — |
| `spacer` | 0x05 | — |
| `meter` | 0x06 | — |
| `button` | 0x07 | text (the label) |
| `check` | 0x08 | text (the label) |
| `radio` | 0x09 | text (the label) |
| `input` | 0x0A | — |
| `list` | 0x0B | `item` |
| `grid` | 0x0C | — |
| `canvas` | 0x0D | `sprite` |
| `sprite` | 0x0E | — |
| `menu` | — | `item` |
| `item` | — | text (the label) |
| `script` | — | — |

Exactly one `app` per document; 1–8 `card`s; at most one `grid` and one
`canvas` per app (each owns a dedicated claim and the claim cap is 8 per
owner, SPEC.md §50.2); at most one `script`; at most 5 `menu`s
(`MENU_APPMAX`, SPEC.md §12.2).

### 3.3 Attributes, element by element

Attributes common to every flow component (`label`…`canvas`):

| attr | type | default | compiled to |
|---|---|---|---|
| `id` | name | — | required on any component a script or event names |
| `w` | cells 0–160 | 0 = natural | REC_COMP w |
| `h` | rows 0–40 | 0 = natural | REC_COMP h |
| `style` | tokens | empty | style byte bits 0–1 (§3.5) |
| `align` | `left`/`center`/`right` | `left` | style byte bits 2–3 |
| `br` | bool | 0 | `CF_BREAK` |
| `hidden` | bool | 0 | `CF_HIDDEN` |
| `disabled` | bool | 0 | `CF_DISABLED` |

Per element:

| element | attribute | type | default | limit / note |
|---|---|---|---|---|
| `app` | `name` | string | required | ≤ 15 chars — the header name field |
| | `vm` | KB | 16 | 16–32; the VM claim ask |
| `card` | `id` | name | required | compiled to card index in document order |
| `label` | — | | | content → `text` prop (atom); one line, no wrap |
| `text` | — | | | content → `text` prop (atom); wraps in the flow walk |
| `rule` | — | | | `w`=0 spans the full row |
| `box` | — | | | `w`,`h` required, ≥ 2×1 |
| `spacer` | — | | | `w` required |
| `meter` | `value` | int | 0 | 0..max → `value` prop |
| | `max` | int | 100 | 1–32000 → `max` prop |
| `button` | `onclick` | fn name | — | content → `label` prop |
| `check` | `checked` | bool | 0 | → `checked` prop |
| | `onchange` | fn name | — | |
| `radio` | `group` | name | required | → `group` prop (atom); one checked per group |
| | `checked` | bool | 0 | |
| | `onchange` | fn name | — | |
| `input` | `cols` | int | 20 | 2–60 → `cols` prop |
| | `text` | string | empty | initial contents → `text` prop |
| | `onchange` | fn name | — | fires on Enter |
| | `onkey` | fn name | — | fires per keystroke |
| `list` | `rows` | int | 8 | 1–40 visible rows → `rows` prop |
| | `onselect` | fn name | — | |
| `grid` | `cols` | int | required | 1–26 |
| | `rows` | int | required | 1–256, and cols×rows ≤ 6,140 (§5.6) |
| | `onselect` | fn name | — | selection moved |
| | `onedit` | fn name | — | a cell committed from the formula bar |
| | `oncalc` | fn name | — | a recalculation finished |
| `canvas` | `w` | px | required | multiple of 8, 64–320 |
| | `h` | px | required | 32–160 |
| | `ink` | colour | `black` | the default sprite colour → `ink` prop (§6.10.7) |
| | `paper` | colour | `white` | the background → `paper` prop (§6.10.7) |
| | `walls` | string | `TBLR` | subset of `TBLR`: bouncing edges; missing edges are open. Compiled to a `PK_INT` edge mask, T=1 B=2 L=4 R=8 (§6.10.1); an absent attribute compiles to no record and the reader supplies 0xF |
| | `tick` | frames | 0 | 0 = no ontick; 1–255 = every N frames |
| | `onkey` | fn name | — | key transitions while the game runs |
| | `oncollide` | fn name | — | sprite–sprite AABB overlap |
| | `onwall` | fn name | — | sprite bounced on a wall edge |
| | `onscore` | fn name | — | sprite left through an open edge |
| | `ontick` | fn name | — | requires `tick` ≥ 1; the handler is bound by §4.11.1 and the bound BITES — 64 straight-line ops, **no backward jump and no call of any kind, builtins included**. A counter into a `<meter>` is what fits; a formatted label is not, because formatting needs `str()` and `str()` is a call |
| `sprite` | `img` | name | required | a `.WSP` sprite name → a `PK_SPRITE` record **named by atom 11 `frame`** — no `img` atom exists; the record doubles as the `frame` property's initial value (§6.10) |
| | `x`,`y` | px, signed | 0 | initial position |
| | `shown` | bool | 1 | |
| | `color` | colour | the canvas's `ink` | this sprite's ink → `color` prop (§6.10.7). Pack-time only: it is **not** on §6.10's script surface |
| `menu` | `title` | string | required | ≤ 8 chars |
| `item` | `oncommand` | fn name | — | menu items only; content = the label, ≤ 24 glyphs |
| `script` | `src` | 8.3 name | required | the `.WJS` file; **no inline script** — the runtime never parses text, and the pack step is the only compiler surface |

Any attribute not in these tables — on any element — refuses at pack,
naming the attribute and the element (§10.5). Cell values inside a `<grid>`
come from Loom's grid editor / the demo sources' `.WFX` sheet file (§11.2),
not from WML attributes.

### 3.4 Events

The complete event vocabulary, and what each carries in its ring record
(§4.9; `data1`/`data2` are the two words):

| event | fires when | data1 | data2 |
|---|---|---|---|
| `onclick` | a button fires (arm/fire complete, SPEC.md §13.8) | 0 | 0 |
| `onchange` | check/radio toggled; input committed with Enter | new value (0/1) or 0 | 0 |
| `onkey` | input: each keystroke. canvas: key transition | ASCII (0 if none) | input: scan code; canvas: 1 down / 0 up |
| `onselect` | list or grid selection moved | new index / row | 0 / col |
| `onedit` | grid cell committed | row | col |
| `oncalc` | grid recalculation completed | changed-cell count | 0 |
| `oncollide` | two sprites' AABBs overlap this frame | comp_id A | comp_id B |
| `onwall` | sprite bounced (velocity component negated) | sprite comp_id | edge: 0 T, 1 B, 2 L, 3 R |
| `onscore` | sprite fully crossed an open edge | sprite comp_id | edge code |
| `ontick` | every N canvas frames | frame counter low word | 0 |
| `oncommand` | a menu item chosen | menu index | item index |
| `ontimer` | a `timer()` expired (internal) | function index | 0 |
| `onalert` | an alert dismissed (internal) | function index | button: 1 OK/Yes, 0 Cancel/No |

There is **no hover event of any kind** — no passive mouse-move reaches a
package on this machine (`W_ONDRAG` tracks only between the press and the
release of one gesture, and polling `OSAPI_MOUSE` alongside tracking is
forbidden, SPEC.md §13.7). The packer rejects `onhover`, `onmouseover`,
`onmouseout` and any unknown `on*` attribute with the sentence in §10.5.

### 3.5 Style — the closed set

`style` accepts a space-separated subset of exactly two tokens: `bold`,
`invert`. `align` accepts `left`, `center`, `right`. `w` and `h` size in
cells. **That is the entire styling system.** There are no colors, no
fonts, no sizes, no margins, no hover states, no CSS of any kind; the
packer rejects unknown vocabulary with a message naming the platform fact
(§10.5), because the discovery must happen at pack, never at run.

**The canvas's palette (§6.10.7) is not an exception to that sentence, and
the line between them is the one §9.2 now draws**: `ink`, `paper` and
`color` are attributes of a `<canvas>` and its `<sprite>`s — of the game's
ART — and there is no colour vocabulary on any flow component, in the style
byte or beside it. A label, a button, a grid cell and an alert are exactly
as colourless as they were. §9.2 has the reasoning and §13.2 prices what
carrying it to the flow components would cost.

### 3.6 Sprite art — the `.WSP` source

A project with sprites carries `SPRITES.WSP`, plain text:

```
sprite <name> <w_px> <h_px> [<frames>]
<h_px rows of exactly w_px characters, per frame, frames separated by a line "-">
```

`#` is ink, `.` is background; any other character in a row is a pack
error. **There are no comments in a `.WSP`** — `#` is ink, so a comment
character cannot be one, and the `#`-comment the `.WFX` takes (§11.2) is a
live trap between two sibling file formats: a `#` line at the top of a
`.WSP` refuses with `art before any sprite line`, which points at the art
rather than at the comment. Said here because both halves of that trap are in
this document. `w_px` a multiple of 8 (8–64), `h_px` 1–64, frames 1–8. The packer
renders each frame to §2.11's image bytes (ink = 1, final screen polarity)
and derives the AND mask as the bitwise NOT of coverage — a background
pixel inside the sprite's rectangle is **transparent**, not white; a
sprite that needs opaque white paints `#` in a frame of its own design.

---

## 4. WJS — the script language

### 4.1 The language

WJS is a C-like statement subset of JavaScript, honest about the machine
under it: **16-bit signed integers are THE number type** (this toolchain
has no long and no float, SPEC.md §73.7, and the VM inherits that rather
than hiding it), strings are immutable, arrays are fixed-size, and there
are **no objects, no prototypes, no `this`, no `new`, no closures, no
nested functions, no try/catch, no regex, no eval**. The only structured
values are component handles, resolved at pack time from WML `id`s.

JS is **event handlers only, by construction**: handlers are named in
markup (`onclick="doAdd"` names a top-level function) and there is no other
entry point — no top-level statements execute (top level is declarations
only), no per-frame callback exists (§9.3), and the game loop never runs a
bytecode op.

### 4.2 Grammar

```ebnf
program     = { vardecl | fundecl } ;
vardecl     = "var" ident [ "=" initexpr ] ";" ;
initexpr    = number | string | "true" | "false" | "null"
            | "array" "(" number ")" ;
fundecl     = "function" ident "(" [ ident { "," ident } ] ")" block ;
block       = "{" { statement } "}" ;
statement   = block | vardecl | ifstmt | whilestmt | forstmt
            | "break" ";" | "continue" ";"
            | "return" [ expr ] ";"
            | ident ( "++" | "--" ) ";"
            | exprstmt ;
ifstmt      = "if" "(" expr ")" statement [ "else" statement ] ;
whilestmt   = "while" "(" expr ")" statement ;
forstmt     = "for" "(" [ forinit ] ";" [ expr ] ";" [ forstep ] ")"
              statement ;
forinit     = assign | vardecl-no-semi ;
forstep     = assign | ident ( "++" | "--" ) ;
exprstmt    = ( assign | expr ) ";" ;
assign      = lvalue "=" expr ;
lvalue      = ident | ident "[" expr "]" | ident "." ident ;
expr        = orexpr ;
orexpr      = andexpr { "||" andexpr } ;
andexpr     = eqexpr { "&&" eqexpr } ;
eqexpr      = relexpr { ( "==" | "!=" ) relexpr } ;
relexpr     = addexpr { ( "<" | "<=" | ">" | ">=" ) addexpr } ;
addexpr     = mulexpr { ( "+" | "-" ) mulexpr } ;
mulexpr     = unary  { ( "*" | "/" | "%" ) unary } ;
unary       = ( "-" | "!" ) unary | postfix ;
postfix     = primary { "(" [ args ] ")" | "[" expr "]" | "." ident
                        [ "(" [ args ] ")" ] } ;
args        = expr { "," expr } ;
primary     = number | string | "true" | "false" | "null"
            | ident | "(" expr ")" ;
number      = decimal 0..32767, or "-" applied by unary ;
string      = '"' chars '"'  (folded to 0x20..0x7E; \" \\ \n are the only
                              escapes; length after escapes 1..255) ;
ident       = [A-Za-z_][A-Za-z0-9_]* , ≤ 31 chars, case-sensitive ;
comment     = "//" to end of line, or "/*" ... "*/" ;
```

**`""` IS A PACK ERROR, and it is a consequence rather than an oversight.**
Every string literal interns as an atom (§2.7), an atom's length byte is
1..255, and there is no zero-length atom — so the syntax cannot write the
empty string that §4.4's truth table nonetheless names as a falsy value. The
value exists; the literal does not. An author who wants one builds it:
`substr(s, 0, 0)`. The refusal is `empty string: an atom is 1..255 bytes
(WEAVE-SPEC 2.7)`.

Limits, enforced at pack: ≤ 128 functions, ≤ 128 globals, ≤ 8 parameters,
≤ 16 locals per function (parameters included), ≤ 64 `var` initializers of
kind `array`, array size 1–2048 (and it must fit the arena, §4.7). `var`
inside a function declares a local; locals have function scope (no block
scoping). Redeclaration, use-before-declaration of a local, `break`/
`continue` outside a loop, and assignment to a parameterless function name
are pack errors.

An identifier in expression position resolves in this order, pinned:
local, global, component id (from WML), function name (legal only as a
callback argument, §4.6.6, or a call). Anything else is a pack error
naming the identifier.

### 4.3 The value model

Every WJS value is a **4-byte tagged cell**: tag word + payload word.

| tag | type | payload |
|---|---|---|
| 0 | int | signed 16-bit value |
| 1 | string | handle index (§4.8) |
| 2 | array | handle index |
| 3 | component | comp_id (0 = app) |
| 4 | null | 0 |
| 5 | bool | 0 or 1 |

Payloads of strings and arrays are **handles, never pointers** — indices
into the handle table in the VM claim — so the compacting collector moves
arena bytes without hunting roots, and the claims' own movability
(SPEC.md §66) stays a later, three-word adoption. Tags ≥ 6 do not exist;
an implementation that reads one has a corrupt claim and stops the script
with §10.6's sentence.

### 4.4 Semantics

- **Arithmetic** is 16-bit signed, two's complement, **wrapping on
  overflow** — defined behaviour, not an error. `/` truncates toward zero;
  `%` takes the dividend's sign; `/ 0` and `% 0` stop the handler with the
  script-error sentence (§10.6). `+` on two strings concatenates (result
  ≤ 255 bytes or script error); `+` on any other mixed pair, and every
  other arithmetic op on non-ints, is a script error.
- **`-32768 / -1` is `-32768`**, and `-32768 % -1` is `0`. It is named
  because it is the one arithmetic case where the machine and the model
  part company by construction rather than by anybody's mistake: the
  mathematical quotient is 32,768, wrapping is the rule above, and the
  8086's `idiv` does not wrap it — it raises **INT 0**, the same vector
  as divide-by-zero, with no handler installed in a package. So the
  implementation tests for the pair before dividing and answers the
  wrapped value; without that the app does not report a script error, the
  machine hangs. (The model's `wrap16(abs(a)//abs(b))` reaches the same
  answer by arithmetic and cannot see the trap.)
- **Comparisons**: `==`/`!=` compare tag and payload (strings by contents,
  byte-wise); `<` `<=` `>` `>=` require two ints or two strings (bytewise
  order) — anything else is a script error.
- **Truth**: `false`, `null`, int 0 and the empty string are false;
  everything else is true. `&&`/`||` are short-circuit and yield the
  deciding VALUE (JS semantics), compiled by §4.6.4's pattern; `!` yields
  a bool.
- **Strings are immutable**; all construction goes through `+`, `str()`,
  `substr()`. Max length 255.
- **Arrays are fixed-size int arrays**: `a[i]` reads and writes ints only;
  index out of range is a script error. Arrays cannot be resized, nested,
  or compared except by handle identity (`==` on two arrays compares
  handles).
- **Component properties and methods** (`c.text`, `g.cell(r,1)`) compile
  to `GETP`/`SETP`/`CALLM` with well-known atom ids — §6 defines, per
  component, which are legal, their types, and their price. A property
  read of the wrong type or an unknown atom on that ctype is a script
  error at run time in v1 (the packer checks what it can see statically:
  a literal `ident.prop` pairing against §6's tables).
- **Handlers run one at a time, to completion**, in event order — §4.9.
  There is no re-entrancy and no nesting; `alert()` and `timer()` return
  immediately and their callbacks arrive as later events.

### 4.5 The bytecode

Byte-oriented; one opcode byte, then operands. 38 opcodes, 0x00–0x25;
**the dispatch table is exactly 38 entries** and is generated by
`weavesim --emit-optab` so the model and the 8086 core cannot drift.
`rel16` operands are signed words relative to the byte after the operand.
Stack effects list pops → pushes.

| op | mnemonic | operands | stack | notes |
|---|---|---|---|---|
| 0x00 | `HALT` | — | any → 0 | end of handler; clears the eval stack |
| 0x01 | `PUSHI` | imm16 | → int | |
| 0x02 | `PUSHA` | atom8 | → str | pushes the atom's string (no copy: a static handle, §4.8) |
| 0x03 | `PUSHN` | — | → null | |
| 0x04 | `PUSHB` | imm8 | → bool | 0 or 1 |
| 0x05 | `PUSHC` | comp8 | → comp | |
| 0x06 | `LDG` | g8 | → v | |
| 0x07 | `STG` | g8 | v → | |
| 0x08 | `LDL` | l8 | → v | frame-relative |
| 0x09 | `STL` | l8 | v → | |
| 0x0A | `POP` | — | v → | |
| 0x0B | `DUP` | — | v → v v | |
| 0x0C | `ADD` | — | a b → r | int+int; str+str concat |
| 0x0D | `SUB` | — | a b → r | |
| 0x0E | `MUL` | — | a b → r | |
| 0x0F | `DIV` | — | a b → r | truncating; /0 = script error |
| 0x10 | `MOD` | — | a b → r | |
| 0x11 | `NEG` | — | a → r | |
| 0x12 | `EQ` | — | a b → bool | |
| 0x13 | `NE` | — | a b → bool | |
| 0x14 | `LT` | — | a b → bool | |
| 0x15 | `LE` | — | a b → bool | |
| 0x16 | `GT` | — | a b → bool | |
| 0x17 | `GE` | — | a b → bool | |
| 0x18 | `NOT` | — | a → bool | |
| 0x19 | `JMP` | rel16 | — | |
| 0x1A | `JZ` | rel16 | v → | jump when v is falsy |
| 0x1B | `JNZ` | rel16 | v → | jump when v is truthy |
| 0x1C | `CALL` | f8 | args → | pushes a frame; §4.7.1 |
| 0x1D | `RET` | — | v → v | pops the frame, leaves v for the caller |
| 0x1E | `GETP` | atom8 | comp → v | component property read |
| 0x1F | `SETP` | atom8 | comp v → | component property write |
| 0x20 | `CALLM` | atom8 argc8 | comp args → v | native component method |
| 0x21 | `BUILT` | b8 argc8 | args → v | builtin (§8.1) |
| 0x22 | `INCG` | g8 | — | global int += 1 (wrapping) |
| 0x23 | `DECG` | g8 | — | global int -= 1 |
| 0x24 | `AGET` | — | arr idx → int | |
| 0x25 | `ASET` | — | arr idx v → | v must be int |

A function with no `return` falls off its end: the compiler emits
`PUSHN` + `RET` there (handlers' return values are discarded). `HALT`
appears only as the compiled body of an empty function table's guard and
at the end of §4.11's stop path; handlers end in `RET`.

#### 4.5.1 Every indexed operand is bounds-checked at dispatch

**Binding, and it is a rule about hostile bytes rather than about
correctness.** §2.8's CODE section is validated at load only as far as its
*function table* — count, per-function offset, `nargs`, `nlocals` — because
that is what can be checked in one pass; the bodies are a byte stream whose
instruction boundaries are not knowable without decoding them, and a
decoder that walks them still cannot prove that a jump lands on one. A
`.WAB` on a disk need never have been through a packer (§10.4), so the
guarantees §4.6's compiler makes do not travel with the file, and an
operand believed on sight indexes a table with a number nobody wrote.

The dispatcher therefore checks, per op, before it is obeyed:

| operand | bound | else |
|---|---|---|
| the opcode byte | < 38 | `bad opcode.` |
| `LDG` `STG` `INCG` `DECG` g8 | < 128 (§2.8's cap) | `bad opcode.` |
| `LDL` `STL` l8 | < the current frame's `nlocals` | `bad opcode.` |
| `CALL` f8 | < the function count | `bad opcode.` |
| `BUILT` b8 | < 12 (§8.1) | `bad builtin.` |
| `PUSHA` atom8 | an atom this bundle can name (§2.7) | `bad opcode.` |
| `JMP` `JZ` `JNZ` target | inside the CODE section's body | `bad opcode.` |
| `PUSHC` comp8, `GETP`/`SETP`/`CALLM` atom8 | — | resolved natively, which already answers `no component %d.` / `no property "%s" on a %s.` |

Six compares and no table (`AGET`/`ASET` were already bounds-checked by
§4.4, and `PUSHI`/`PUSHB`/`PUSHN`/`POP`/`DUP`/`RET`/the arithmetic take no
index at all). The cost is under 3% of the §4.12 contract and the
alternative is a package that writes into its own claim at an address a
corrupt file chose. A jump that lands *inside* another instruction's
operand is not detectable this way and is not meant to be: what these
bounds guarantee is that such a stream can only run garbage **inside the
VM's own claim** and will meet one of the sentences above, never that it
runs the program its author wrote.

### 4.6 Code generation — normative templates

Two independent compilers must emit **identical bytes** from identical
source, so emission is pinned per production. No optimisation of any kind:
no constant folding, no dead-code elimination, no peephole, no
strength-reduction. Left operands compile before right operands; arguments
compile left to right.

#### 4.6.1 Statements

- `expr ;` → [expr] `POP`. A call statement whose value is void-shaped
  still pushes (all calls push) and still pops.
- `lvalue = expr ;` → ident global: [expr] `STG g`; local: [expr] `STL l`;
  `a[i] = e` → [a] [i] [e] `ASET`; `c.p = e` → [c] [e] `SETP atom`.
- `g++ ;` where g is a global → `INCG g`; `g-- ;` → `DECG g`. On a local:
  `LDL l` `PUSHI 1` `ADD` `STL l` (and `SUB` for `--`). `++`/`--` exist
  only as statements.
- `return ;` → `PUSHN` `RET`; `return e ;` → [e] `RET`.

#### 4.6.2 `if`

```
if (c) A          [c] JZ Lend  [A] Lend:
if (c) A else B   [c] JZ Lelse [A] JMP Lend  Lelse: [B]  Lend:
```

#### 4.6.3 Loops

```
while (c) A    Ltop: [c] JZ Lend [A] JMP Ltop Lend:
for (i;c;s) A  [i] Ltop: [c] JZ Lend [A] Lstep: [s] JMP Ltop Lend:
```

An omitted `for` condition compiles as `PUSHB 1`. `break` → `JMP Lend`;
`continue` → `JMP Lstep` (`Ltop` in a `while`). Jump displacements are
resolved in a single backpatch pass; forward references patch to the final
offsets — there is exactly one encoding, so no ambiguity survives.

#### 4.6.4 `&&`, `||`, `!`

```
a && b    [a] DUP JZ Lend  POP [b]  Lend:
a || b    [a] DUP JNZ Lend POP [b]  Lend:
!a        [a] NOT
```

#### 4.6.5 Calls, properties, methods, indexing

```
f(a1,a2)      [a1] [a2] CALL f      (argc must equal nargs — pack error else)
c.p           PUSHC c  GETP atom      (or [expr] GETP when c is a variable)
c.m(a1)       PUSHC c  [a1] CALLM atom,1
a[i]          [a] [i] AGET
builtin(...)  [args] BUILT b,argc
```

A component named directly by its WML id compiles to `PUSHC comp_id`; a
component held in a variable compiles to the variable load. Builtins are
recognised by name (§8.1) before globals — shadowing a builtin name with a
global is a pack error.

#### 4.6.6 Callback arguments

Where a builtin takes a callback (`alert`'s second argument, `timer`'s
second), the argument **must** be an identifier naming a top-level
function; the compiler emits `PUSHI function-index`. Functions are not
values anywhere else — passing, storing or comparing one is a pack error.

### 4.7 The VM claim layout

One claim per instance, movable (§1.2.6), default 16KB, header-declared 16–32KB.
`S` = claim size in bytes. All offsets from the claim base:

| offset | size | region |
|---|---|---|
| 0x0000 | 512 | globals: 128 × 4-byte cells, zeroed, then initializers applied |
| 0x0200 | 1,024 | handle table: 256 × 4 bytes (§4.8) |
| 0x0600 | 256 | eval stack: 64 × 4-byte cells |
| 0x0700 | 128 | frame stack: 16 × 6-byte frames + 32 pad |
| 0x0780 | 128 | event ring: 16 × 8-byte records (§4.9) |
| 0x0800 | 128 | reserved (§5.3's FX eval stack is **not** here — below) |
| 0x0880 | S−0x0880−2,064 | string arena |
| S−2,064 | 2,048 | array arena |
| S−16 | 16 | hot scratch: slice counter, budget, ring head/tail, GC request — parked in the claim's top 16 bytes, not package bss (the measured RunCPM TCG lesson: a bss word sharing a page with translated code cost 5×) |

Eval-stack overflow (64 cells, locals included) and frame overflow (call
depth 16) stop the handler with §10.6's sentence. The CPU stacks (1,024
UI / 384 worker) never carry VM state.

**A refusal leaves at the slice's own depth.** Every refusal funnels through
`wvm_exit` to the slice's return, and some are taken inside a helper - an
eval-stack overflow is `wvm_pushv`'s, inside CALL's fill of the locals with a
word of CALL's pushed above its return address - so `_wvm_slice` puts SP
back to the depth its entry banked (`wvm_ssp`, not BP, which a native may
lose) before it pops what it banked. Until it did, that
overflow returned to C through a saved register; `vmcorpus/12errstk.wjs` is
the case (a frame of an argument and five locals: some ten calls deep it
overflows), and the base hangs on it.

**The 128 bytes at 0x0800 are reserved, not the FX eval stack.** The FX
VM's hot memory is the GRID claim — every `FCELL` and every aggregate reads
it — and an 8086 has two data segment registers, one of which is the RPN
stream's; a stack in the VM claim would need a third. So §5.3's sixteen
6-byte slots are 96 bytes of the RUNTIME's own bss, where a value that never
outlives one `wfx_eval` call belongs, and the region here stays reserved so
that no offset in this table moves. It is also what lets the FX VM run in
§12.1.2's boot sector with **no VM claim bound at all** — the two cores are
independent, and the corpus proves it by not providing one.

#### 4.7.1 Frames and locals

A frame is 6 bytes: return offset word (bytecode offset of the next
instruction in the CALLER), frame base word (eval-stack cell index), fn
index byte, nlocals byte. `CALL f`: base = sp − nargs; cells
[base, base+nlocals) become the locals, non-argument locals zeroed to
null; sp = base + nlocals. `RET`: pops the value, sets sp = base, pushes
the value, pops the frame. A handler invocation starts with its event's
values as arguments per §4.9.1.

#### 4.7.2 The hot scratch, byte by byte

All offsets from `S−16`:

| offset | size | field |
|---|---|---|
| +0 | 2 | `HS_BUDGET` — ops allowed in the current slice (§4.10) |
| +2 | 2 | `HS_LEFT` — ops still owed in the current slice; 0 = exhausted |
| +4 | 1 | `HS_RHEAD` — the ring's oldest slot, 0–15 |
| +5 | 1 | `HS_RCOUNT` — records queued, 0–16 |
| +6 | 1 | `HS_GCREQ` — 1 = an allocation did not fit; collect between slices |
| +7 | 1 | `HS_STATE` — 0 idle, 1 a handler is part-run, 2 stopped by §4.11 |
| +8 | 2 | `HS_SEED` — `rand()`'s LCG state (§8.1) |
| +10 | 6 | 0. Reserved; a reader must not assume a meaning for them |

They are here rather than in the package's `.bss` for the reason the layout
table gives (RunCPM's translated-code page cost 5× when a hot bss word
shared it). `HS_LEFT` is the value that survives a slice; inside the
dispatch loop it may be held in a register and written back once on the way
out, which is what makes the budget cost one `dec`/`jnz` per op rather than
a memory round trip.

### 4.8 The handle table and the collector

Handle-table entry, 4 bytes: arena offset word (0xFFFF = free), type byte
(0 free, 1 string, 2 array, 3 static string), flags byte (bit 0 = mark).
Type 3 names an ATOMS-pool string in the bundle claim: `PUSHA` binds atoms
to static handles on first use — never copied, never collected, never
compacted by the collector (the bundle is read-only; when the HEAP moves it,
`wvm_bseg` is rewritten and the handle's offset is unchanged, §1.2.6).

Arena objects carry a 4-byte header: total size word (header + payload,
rounded even), handle byte, flags byte. String payload: length byte + up
to 255 bytes. Array payload: count word + count words.

**The collector is compacting mark-sweep and runs only BETWEEN slices** —
never mid-slice, never under the gfx lock. Trigger: an allocation that
does not fit its arena sets the GC-request scratch byte and ends the slice
early; the wake handler collects, then resumes the handler and retries the
allocation; if it still does not fit, the script stops with §10.6's
out-of-space sentence. Mark roots: the 128 globals, the live eval-stack
cells, **and the runtime's own component-string slots** (§4.8.1). Event
records carry no handles and are not roots. Sweep frees unmarked
non-static handles; compaction slides each arena's live objects down in
address order and rewrites only the handle-table offsets — no other value
in the system holds an arena address, by construction.

**Retrying an allocation means re-executing the op, not resuming inside
it.** So an allocating op reads its operands from the eval stack *without
popping them*, and on a GC request rewinds the bytecode pointer to its own
opcode byte and ends the slice with the stack exactly as it found it. The
ops that can allocate are `ADD` (string concatenation), `GETP` on a
property whose value is not already a handle, `CALLM` returning a string,
and `BUILT` for `str`, `substr` and `array`. Nothing else touches an arena.

#### 4.8.1 The component-string slots are roots

A component's `text` or `label` starts as an ATOMS-pool atom and becomes,
the first time script writes one, an ordinary arena string — so the
runtime holds **one handle per comp_id** for it, and a `<list>` that has
had `set(i, s)` called on it holds one per overridden item. Those handles
are reachable from no global and no stack cell, so they are **roots**;
a collector that misses them frees the string a label is *currently
displaying* the moment a later handler fills the arena — a label that goes
to garbage on some unrelated handler and never on the one that set it.

The list-item overrides come out of a **64-entry pool** shared by every
list in the bundle — `(comp_id, item index, handle)`, searched linearly and
skipped entirely while it is empty, which is every app that never calls
`set`. The 65th override refuses with §10.6's `out of string space.`; 64 is
one full `<list>` (§2.6.1's own item cap), and a second list that rewrites
all of its items is the case that pays. Recorded as a bound rather than
discovered: an app meets a sentence that says what ran out.

### 4.9 The event ring

16 slots × 8 bytes, in the VM claim (§4.7): comp_id byte, event-atom byte,
data1 word, data2 word, reserved word. Kernel callbacks — running under
the gfx lock — enqueue and post `OSAPI_WM_WAKE`; the wake handler drains.
Exactly **one handler runs at a time, to completion, in ring order**;
events arriving mid-handler queue behind it. That is the entire
re-entrancy rule — no locks, no nesting.

**The overflow policy** (binding, in this order):

1. **Keys are never dropped by coalescing.** Every `onkey` enqueues.
2. `onchange`, `onselect`, `onclick` and `onscore` **coalesce per
   component**: an incoming record replaces a queued record with the same
   comp_id and atom — newest wins — whether or not the ring is full.
3. `ontimer` and `ontick` **collapse to one**: at most one of each queued;
   a new one replaces it.
4. A full ring receiving a key event drops the **newest queued non-key
   event** to make room.
5. A ring genuinely full of key events answers the next key with a **BEL**
   (`OSAPI_SND_TONE` beep — the RunCPM precedent) rather than silence, and
   the key is refused.

The policy above is written about a QUEUE and the storage is a RING, and
the two differ in exactly one place, so it is pinned here. The ring is
`HS_RHEAD` (the oldest slot) plus `HS_RCOUNT` (§4.7.2); the *k*th oldest
record is slot `(head + k) mod 16`. Rules 2 and 3 both replace an existing
record, and they do not replace it in the same place:

- **Rule 2 (coalesce) overwrites the record where it stands** — the queue's
  order does not change and a click that lands twice on one button is
  answered once, at the position of the first.
- **Rule 3 (collapse) removes and re-appends** — the surviving `ontimer` or
  `ontick` is the NEWEST, at the BACK. Removing from the middle of a ring
  slides the records after it down one slot and decrements `HS_RCOUNT`;
  at most 15 8-byte moves, on a path that fires at most 18 times a second.
- **Rule 4** removes by the same slide, scanning from the newest end for
  the first non-key record, then appends the key.

An implementation that coalesced by remove-and-append would reorder events
that the model keeps in order, which is invisible in every single-event
test and is exactly the kind of difference the `weavevm` corpus (§12.3)
exists to catch.

#### 4.9.1 Handler invocation

Dequeuing a record whose (comp, atom) resolves to a bound function invokes
it with arguments = the record's meaningful words per §3.4's table, in
that order, as ints (comp events on components the handler already knows —
the component itself is not passed). A record with no binding is
discarded. `ontimer`/`onalert` records invoke the function named by data1
with data2 as the single argument (alert) or none (timer).

"The record's meaningful words" is pinned as a count, because §3.4's table
spells a word that is always zero as `0` and an implementer reading it
cannot tell "this word means nothing" from "this word is usually nought":

| event | args | event | args |
|---|---|---|---|
| `onclick` | 0 | `oncollide` | 2 |
| `onchange` | 1 | `onwall` | 2 |
| `onkey` | 2 | `onscore` | 2 |
| `onselect` | 2 | `ontick` | 1 |
| `onedit` | 2 | `oncommand` | 2 |
| `oncalc` | 1 | | |

and the list is then **padded with int 0 or truncated to the handler's own
`nargs`** (§2.8), so a `function onKey(ch)` written against a two-word
event is legal and gets the first word. Every argument arrives as an int
(tag 0), sign-extended from the record's word.

### 4.10 The slice model

RunCPM's adaptive ONWAKE discipline (SPEC.md §74.1), with the family's own
numbers:

- Budget unit: one dispatched op (WVM op or FX op, both count 1).
- **Start budget `256 << cpu tier`** (256 on an 8086), **floor 128, cap
  1,536 ops per slice.**
- At the contracted 10–30k ops/s (§4.12), 1,536 ops is **51–154 ms** — the
  cap alone can span one to three ticks on the slow end, and the halving
  arm below is what keeps the desktop responsive there.
- Doubled after four same-tick exhaustions; halved when a slice spans two
  ticks; only exhausted slices are timed.
- The wake re-posts **only while a handler is unfinished or the ring is
  non-empty** — an idle app costs zero CPU (a spinning wake is ~1,400
  task switches/s of dead UI task at 693 µs each).
- File-touching builtins (`saveState`/`loadState`) execute inside the
  slice, on the UI task, where file slots are legal.

### 4.11 The runaway script

A handler still unfinished after **90 ticks (~4.9 s at 18.2 Hz)** raises
the shared alert (`os88ui_ask`): **`Script is still running. Stop it?`**
with buttons **`Yes` / `No`**. Yes abandons the handler (eval and frame
stacks cleared, ring preserved, globals as they are); No re-arms the counter
for another 90 ticks. The runaway loop is a designed path with a designed
sentence, not a hang.

**The buttons are `Yes` / `No` because the shared alert's button sets are
fixed** — `OK`, `Yes`/`No`, `Save`/`Discard`/`Cancel`, and no more
(SPEC.md §75.3, `apps/os88ui.inc`): that engine's whole argument is that it
costs each package 607 bytes of its own image rather than the kernel 1,067,
and a per-caller label table is the first thing that would undo it. So the
question is asked as a question, in 33 characters against `OS88UI_AMAX`'s
34.

#### 4.11.1 The `ontick` budget

An `ontick` handler is bound at **≤ 64 emitted bytecode ops, no backward
jump, no CALL** — statically checkable, and the packer **rejects** a
handler over the bound with §10.5's sentence (at 18 fps, 64 ops is ~1,150
ops/s, under 10% of the VM contract). Per-frame JS beyond that is
arithmetically impossible on this machine (§9.3) and is refused at pack,
not discovered on an XT.

**Counted as the compiler emits them**, one per instruction whatever its
operands, including the `PUSHN`/`RET` every function ends with — so an empty
handler is 2 ops. A backward jump is any patched displacement that goes
negative, which every `while` and `for` back-edge is; a `CALL` is a user call
**or a builtin**, so `tone()` inside an `ontick` handler is a pack error and
the sound belongs in `oncollide` where PONG puts it.

**What FITS, in one line, because the first thing an author reaches for
does not.** A counter into a `<meter>` fits: `secs = secs + 1;
clock.value = secs;` is five ops. A formatted label does not, at any length,
because formatting needs `str()` and `str()` is a call — `out.text = "Hits: "
+ str(hits);` is a pack error however short it looks. Update a label from
`oncollide` or `onscore`, which are human-rate events, and let `ontick` move
numbers (the GAME template drives a meter for exactly this reason).

**The RUNTIME does not re-check it, and the hang is covered without it.**
`w_startt` is armed at each `wvm_begin`, once per **handler invocation** and
not once per frame, so an `ontick` handler that never finishes never re-arms
it and §4.11's alert fires at 90 ticks exactly as for any other runaway. What
the pack-time bound protects is not safety but the frame: a handler that
*finishes* but costs 600 ops eats a third of the VM's second at 18 fps, and
§4.9 rule 3's collapse means the app merely runs slowly. Making the check
exact at load needs an operand-length table for all 38 opcodes, which the
runtime does not otherwise carry (`wvm.inc` decodes each operand inside its
own op body), and a byte-length bound (64 ops is at most 192 bytes) refuses
the extreme cases and passes a hundred single-byte ops. Deferred with that
arithmetic in docs/plans/completed/WEAVE-PLAN.md §4.6.

### 4.12 The contract number

**The WVM contract is 10,000–30,000 bytecode ops/s on the 4.77 MHz
target**, with assembly dispatch (the rcz80 shape: `xor bh,bh / mov
bl,[si] / inc si / shl bx,1 / jmp [cs:bx+wvm_tab]`, DS switched to the VM
claim for the whole slice) — ~500–1,600 ops per 55 ms tick. It is a design
figure derived from the two shipped interpreter cores' slice arithmetic,
**PENDING a field reading** (docs/plans/completed/WEAVE-PLAN.md §4.2); no
performance claim ships on emulator evidence alone (docs/TESTING.md,
docs/FIELD-MACHINES.md). The runtime measures itself: WEAVE's About panel
and Bundle Info banner `WVM: <n> ops/s (measured)`.

**The VM's own variables are READ through `cs:` and WRITTEN through a data
segment** - DS-relative in a C entry, where DS is ours, and inside a slice
through ES = our segment (`[cs:wvm_ourds]`), the bundle put back in ES
before the next fetch. A store through CS is free in real mode and is a
completed #GP on kern_mega, whose CS is a read-only code alias: ~880 clocks
on a 286, and the VM paid it per staging word of every native call, per
CALL and RET, per string descriptor and per slice - ~1,660 a second of
PONG.WAB (docs/plans/KERN-MEGA-PLAN.md 14.163). The dispatch loop above
is untouched; the ES load costs an 8088 ~20 clocks only where no store it
replaces pays for it, on paths that are already a native call, a CALL/RET,
a string or a slice's end.

**How the banner is measured, pinned.** Only **exhausted** slices are
counted, which is §4.10's own rule and the only honest window: a slice that
finished early spent an unknown fraction of its budget. The runtime
accumulates `budget` ops for every slice that came back `MORE`, and the ticks
those slices spanned; when the window reaches 18 ticks it publishes

```
ops/s = (acc / ticks) x 18 + (acc / ticks) / 5 + ((acc mod ticks) x 18) / ticks
```

— which is `acc x 18.2 / ticks` written so that no intermediate leaves 16
bits (`acc/ticks` is at most ~1,700 at the contract's ceiling, and
`acc mod ticks` is under 36). A window that ran longer than 36 ticks is
**discarded rather than scaled**, because at that point the VM was idle for
most of it. Until a full window has closed the banner reads
`WVM: - ops/s (idle)`.

The banner appears in **About and in Bundle Info**, and the second is not a
duplicate: About is a toast and takes itself down in about three seconds
(SPEC.md §59), which is not long enough to copy a five-digit number off a
5150's screen by hand. Bundle Info's line stays until the card is repainted.

---

## 5. FX — the formula language

### 5.1 Grammar

Formulas live in `<grid>` cells and begin with `=`. Case-insensitive
function names and column letters; whitespace free between tokens.

```ebnf
formula   = "=" expr ;
expr      = cmp ;
cmp       = sum [ ( "=" | "<>" | "<" | "<=" | ">" | ">=" ) sum ] ;
sum       = term { ( "+" | "-" ) term } ;
term      = factor { ( "*" | "/" ) factor } ;
factor    = [ "-" ] atom ;
atom      = number | cellref | funcall | "(" expr ")" ;
number    = digits [ "." digits ]  (16.16 range: |value| < 32768;
                                    at most FOUR fraction digits) ;
cellref   = letter digits          (column A..Z, row 1..256) ;
range     = cellref ":" cellref    (legal only as an aggregate argument) ;
funcall   = name "(" arg { "," arg } ")" ;
arg       = expr | range ;
```

A non-formula cell entry is a number (stored as 16.16) or a text label
(stored as a string). Cell references are absolute — there is no `$`
notation and no relative copy-adjust in v1.

**The fraction is bounded at four digits** and a fifth refuses at pack. It is
not an arbitrary cap: 16.16's own resolution is 1/65536 ≈ 0.0000153, so the
fifth decimal place is *below* what the format can store and could not change
the value — all it could do is make two parsers disagree about which way to
round it. Four digits is also what lets the conversion be one 16-bit divide on
the target (`(digits × 65536 + d/2) / d` with `d ≤ 10000`), which is what the
resident compiler (§6.9.2) needs to be able to do the same arithmetic as the
host packer rather than an approximation of it.

### 5.2 The number model

FX values are **32-bit 16.16 fixed point** — legal because the FX VM is
assembly, where 32 bits cost nothing the C subset forbids (SPEC.md §73.7
binds C, not cores). Range ±32,767.9999; overflow wraps (defined);
division by zero yields the error value, which displays as `#DIV0` and
propagates through arithmetic. Comparisons yield 1.0 or 0.0. `ROUND`
rounds half away from zero to an integer value (fraction bits cleared
after rounding).

Crossing into WJS (`cell()` reads, `setCell()` writes) **truncates to the
integer part** in the int's range; out of range is a script error. This
seam is stated, not hidden: WJS is 16-bit, FX is 16.16, and the grid is
FX's domain.

#### 5.2.1 The display form, pinned

A 16.16 value reaches the glass as characters, and `weavegrid` (§12.3)
compares the machine's picture with the model's cell for cell — so the
conversion is part of the contract and not the model's private business.

Given a cell whose value is `v`:

| case | display |
|---|---|
| the error value (§5.2) | `#DIV0` |
| a formula marked CIRC (§5.5) | `#CIRC` |
| a label | its string |
| an empty cell | the empty string |
| otherwise | as below |

```
neg   = v < 0            ; the sign is emitted first and separately
a     = |v|              ; as an unsigned 32-bit magnitude
ip    = a >> 16
cents = ((a & 0xFFFF) * 100) >> 16      ; TRUNCATED, never rounded
if cents == 0:  ip in decimal
else:           ip, '.', cents as EXACTLY TWO digits, then ONE trailing
                '0' removed if the second digit is '0'
```

So `3.5` is `3.5`, `7.25` is `7.25`, `12` is `12`, `1/3` is `0.33`, and
`-0.001` is `-0` — the last is named because it looks like a defect and is
the arithmetic: a magnitude under 1/200 has no cents and an integer part of
zero, and inventing a rounding rule for it would be a second conversion to
keep in step. The truncation is likewise deliberate: rounding at two places
would make `0.999` display `1` while `=A1=1` is false, which is the class of
disagreement a spreadsheet must not have.

### 5.3 The RPN encoding

Formulas compile (shunting-yard, §5.1's precedence, left-associative) to a
byte-oriented RPN stream. FX eval slots are 6 bytes: type byte (0 number,
1 range, 2 error) + pad + 4-byte payload (16.16 value, or packed range
r1,c1,r2,c2 bytes). Stack depth cap 16; a formula deeper than that is
refused at pack.

23 FX opcodes, 0x00–0x16, pinned:

| op | mnemonic | operands | effect |
|---|---|---|---|
| 0x00 | `FEND` | — | end; the single remaining slot is the result |
| 0x01 | `FNUM` | dword | push 16.16 literal |
| 0x02 | `FCELL` | row8 col8 | push that cell's value (label/empty → 0) |
| 0x03 | `FRANGE` | r1 c1 r2 c2 | push a range descriptor |
| 0x04–0x07 | `FADD FSUB FMUL FDIV` | — | a b → r |
| 0x08 | `FNEG` | — | a → −a |
| 0x09–0x0E | `FEQ FNE FLT FLE FGT FGE` | — | a b → 1.0/0.0 |
| 0x0F | `FSUM` | — | range → sum |
| 0x10 | `FMIN` | — | range → min |
| 0x11 | `FMAX` | — | range → max |
| 0x12 | `FAVG` | — | range → mean (0 over an all-empty range) |
| 0x13 | `FCOUNT` | — | range → count of numeric cells |
| 0x14 | `FIF` | — | c a b → (c≠0 ? a : b); both arms already evaluated (eager — stated, and the reason `FIF` cannot guard a `#DIV0`) |
| 0x15 | `FABS` | — | a → |a| |
| 0x16 | `FROUND` | — | a → rounded |

Aggregates walk their range row-major, skipping empty and label cells
(except `FCOUNT`, which counts numeric cells only). A range anywhere but
directly under an aggregate is a pack error. An error value entering any
op yields the error value.

### 5.4 The functions

`SUM MIN MAX AVG COUNT` take exactly one range; `IF(c,a,b)` three
expressions; `ABS(a)` and `ROUND(a)` one. Anything else — any other name,
wrong arity — is a pack error naming the function. This is the whole set;
FX grows by amending this table first.

### 5.5 Recalculation

Row-major with a circular marker — VisiCalc's model, no dependency graph
in v1:

1. **Pass 1**, row-major over formula cells: evaluate each from current
   values (a formula reading a not-yet-recomputed cell sees its previous
   value).
2. **Pass 2**, row-major again. A formula whose pass-2 value differs from
   its pass-1 value is marked **CIRC** and displays `#CIRC`; its pass-2
   value stands.
3. Cells whose displayed value changed mark their rows dirty; paint
   follows §6.9's band discipline.

Recalc is **sliced**: FX ops count against §4.10's slice budget one for
one, and `oncalc` fires (once) when pass 2 completes. Arithmetic for
the stated worst case: 500 formula cells × ~10 ops × 2 passes = 10k FX
ops ≈ 300–600 ms across 7–14 capped slices at ~30–60 µs/FX-op.

Triggers: a cell commit from the formula bar, `setCell()`, `recalc()`.
Multiple triggers before the passes start collapse to one recalculation.

#### 5.5.1 The slice boundary falls INSIDE the passes, so the state is pinned

A recalculation that only ran whole would be the runaway §4.11 exists to
prevent, wearing a different hat: 10k FX ops is 300–600 ms with the desktop
stopped. So the walk is resumable and its state is named here rather than
left to an implementer, because two of the four fields are the ones an
implementation would keep on a stack a slice does not own.

| field | what |
|---|---|
| `pass` | 0 idle, 1 pass 1 running, 2 pass 2 running |
| `cursor` | the next cell index in row-major order, 0..rows×cols |
| `changed` | display strings that have changed so far, for `oncalc` |
| the **pre-walk value** | per formula cell, in its own pool slot (§5.6) |

That is ONE extra value per formula cell and not two, and the arithmetic is
worth writing down because the obvious reading of §5.5 asks for three. §5.5
needs the value a formula had *before the walk* (to count what changed, and to
mark its row) and the value it had *after pass 1* (to decide CIRC) — but the
pass-1 value needs no storage at all: pass 1 leaves it in the cell's own
cached slot, and pass 2 reads it there on its way past, one instruction before
overwriting it. So pass 1 saves the pre-walk value into the slot's second
dword and writes its own answer into the cached one; pass 2 reads the cached
one as its pass-1 comparand, writes its answer over it, and compares its
DISPLAY against the pre-walk value's.

It is per CELL and not a list because the two passes are separated by an
unbounded number of slices: a vector allocated for the duration would be a
second allocation on a heap the app has already been refused against (§10.1),
and a local would not survive the return. `CELLF_ERRWAS` and `CELLF_CIRCWAS`
carry the two bits of the pre-walk DISPLAY that its dword cannot — a value of
zero and `#DIV0` are the same four bytes.

**A trigger arriving mid-walk restarts at pass 1, cursor 0.** That is what
§5.5's "multiple triggers collapse to one" means once the passes can be
interrupted: a `setCell` landing between the two passes has changed an input
the first pass already read, and finishing the walk would publish values from
before it. Restarting is bounded — the trigger came from a handler, handlers
run one at a time (§4.9), and each restart is one more pass over the same
cells.

**`Calculating...` goes in the FORMULA BAR**, not in a status cell: the
family has no status row while a card is up (§10.6.0) and §7.1.1 gives the
grid no chrome of its own. The bar is already the grid's one line of text,
already repainted per commit, and where the eye is after an Enter. Pass 2's
completion restores it to the selected cell's source (§6.9.3).

**The damage rule.** A cell whose DISPLAY string (§5.2.1) differs from what
it displayed before the walk began marks its grid ROW dirty (the cell
record's flags bit 1, §5.6). At the end of pass 2 exactly the dirty visible
rows are re-composed and blitted — one `GFX_BLIT1` each (§6.9.1) — and
nothing else on the card is touched. A recalculation that changes one cell
costs one gfx call, which is §14's `edit one cell` row and the whole reason
the store carries a dirty bit rather than the painter carrying a compare.

### 5.6 The grid claim — the cell store

A dedicated claim, movable (§1.2.6), header-declared (§2.2), one grid per app in v1
(the 8-claims-per-owner cap, SPEC.md §50.2, is why). Layout:

| offset | size | region |
|---|---|---|
| +0 | 16 | header: cols byte, 0, rows word, pool-next word, pool-end word, 8 reserved |
| +16 | rows×cols×4 | the dense cell array, row-major, 4 bytes/cell |
| then | to claim end | the pool: bump-allocated, never freed |

Cell record: kind byte, flags byte, payload word.

| bit | name | meaning |
|---|---|---|
| 0 | `CELLF_CIRC` | §5.5's circular marker; the cell displays `#CIRC` |
| 1 | `CELLF_DIRTY` | the row-dirty mirror (§5.5.1) |
| 2 | `CELLF_ERR` | **the cached value IS the error value** (§5.2); the cell displays `#DIV0` |
| 3 | `CELLF_ERRWAS` | the PRE-WALK value was the error value (§5.5.1) |
| 4 | `CELLF_CIRCWAS` | ...and the cell was marked CIRC before the walk began |
| 5–7 | — | 0 |

Bit 2 is named here because it cannot be inferred: FX's error is not a
number, every one of the 2³² bit patterns of a 16.16 slot is a legal value,
and a cached dword therefore cannot carry "this is `#DIV0`" in itself. An
implementation that reserved a sentinel value instead would make one real
number un-storable and would disagree with the model on the first sheet that
computed it.

| kind | meaning | payload |
|---|---|---|
| 0 | empty | 0 |
| 1 | inline int | signed 16-bit value (a whole number in int range) |
| 2 | pool number | pool offset of a 4-byte 16.16 value |
| 3 | atom label | atom id |
| 4 | bundle formula | pool offset of a **10-byte** slot: FXCODE index word, the 4-byte cached value, the 4-byte pre-walk value (§5.5.1) |
| 5 | pool string | pool offset: length byte + bytes (a runtime `setCell` string, copied in) |
| 6 | **runtime formula** | pool offset of a slot: RPN length word, the 4-byte cached value, the 4-byte pre-walk value, then `len` bytes of §5.3 RPN — the resident compiler's output (§6.9.2) |

Kinds 4 and 6 are one cell kind wearing two addresses. The RPN a bundle
carried is in the BUNDLE claim, which is read-only (§2.1); the RPN
a user typed into the formula bar has nowhere to be but the grid claim's own
pool; a formula bar that wrote it anywhere else would be writing into a
read-only section. The FX VM therefore takes a
(segment, offset) pair for the stream rather than an index, and the only
difference between the two kinds is which segment it is handed.

Both slots carry the **pre-walk value** §5.5.1 requires, which is why kind 4's
slot is 10 bytes and not 6. A runtime formula's slot is `10 + len` bytes and
is bump-allocated like every other pool object: **re-typing a formula into
the same cell allocates a new slot and leaks the old one**, which is stated
rather than discovered — the pool is never freed (this section's own rule),
so a session that edits one formula five hundred times meets `grid pool
full.` (§10.6) and an app that edits a handful does not notice. The
alternative is a free list in a 2KB pool, which is more machinery than the
whole component.

A whole-number store in int range is kind 1 (no pool cost); a fractional
value allocates a pool slot once and overwrites it thereafter. Pool
exhaustion is a script error (§10.6's grid sentence). The packer sizes the
claim as `max(8, ceil((16 + rows×cols×4)/1024) + 2)` KB — the `+2` is a
2KB pool floor, and the 8 is §2.2's claim envelope (the grid byte is 0 or
8–26): a small grid's ask rounds up to 8 and the whole difference goes to
the pool, so its strings and fractional values ride free. The cap is 26,
which therefore **caps rows×cols at 6,140** — stated, because the naive
26×256 grid does NOT fit a 26KB claim once its pool exists, and the
refusal belongs at pack.

---

## 6. The component library

### 6.1 What the library is

The library IS the product: each component is declared in WML, painted by
shared native `.inc` code included by both packages, and **priced here**
in gfx calls from the measured table — 756 µs fixed per gfx call, ~900 µs
per glyph cell, ~71 ms per 78-cell row, and the band composer's 860
µs/call + 173 µs/cell (PERFORMANCE.md Set 68 — the composer's bench; not
Set 65, which is the tracker's 11 kHz question). Everything sits on the
8×8 cell grid, which is what earns `font_run`'s single-store path and
8-aligned blits. §14 is the same pricing as one regenerated table.

Two rules every component inherits so an app author cannot get them
wrong:

- **Disabled is the SPEC.md §47 pen**: `OSAPI_GFX_PEN` sets CDGRAY plus
  the dither flag, the whole control greys, and one predicate feeds the
  paint, the click refusal and the explanation. Verified on a 1bpp
  adapter before any drawing change is called done (SPEC.md §39.4).
- **Nothing repaints more than it changed** (PERFORMANCE.md Part 5): a
  press repaints the pressed control; a keystroke letters ~2 cells; a
  scroll is one `GFX_SCROLL` plus the exposed row; a full-card repaint
  happens at card switch and window resize, priced and shown as such.

### 6.2 `label` and `text`

Wrap nothing — one `font_run` per row, painted on damage or on a `.text`
write. A 20-cell label repaints in ONE call, ~18 ms. `label` is one line,
clipped at its width; `text` wraps at the walk's width — **its own settled
width, never `CW`**: a `<text w="…">` that wrapped at the full row on one
implementation and at its declared width on another would break §12's
determinism contract silently, since the two differ only in a bundle that
declares the attribute — natural height = its wrapped row count. BOLD is
drawn by the library double-striking one pixel right within the composed
band, which is **a second gfx call** (an opaque `font_run`, then a
transparent one a pixel right) — §14's `label` row prices the plain case at
1; INVERT swaps ink and paper for the run (padding is the erase — no
fill-then-letter pair, SPEC.md §27.2).

WJS surface: `text` (get/set string). Setting `.text` repaints only the
component's rows.

### 6.3 `rule`, `box`, `spacer`

One `gfx` call each (`rule` an hline, `box` a frame); `spacer` draws
nothing. Price ~0.8 ms each, paid at card paint only. No WJS surface
beyond `hidden`.

### 6.4 `meter`

A framed horizontal bar. Setting `.value` fills or clears only the
**delta** span: 1 call per change, ~0.8–1 ms. Full paint = 2 calls.
Surface: `value` (get/set int, clamped 0..max), `max` (get).

### 6.5 `button`

Wraps `os88ui_btn` with its arm/fire gesture verbatim (SPEC.md §13.8). A
press repaints only the pressed control: ~2 calls + label cells ≈ 1.5–8
ms. Fires `onclick` on release-inside. Surface: `label` (get/set),
`enabled` (get/set; set repaints through the pen).

### 6.6 `check` and `radio`

Wrap `os88ui_glyph` (12×12). A toggle repaints ONE glyph: 35–50 ms
field-measured (44–64 set bits) — one control, never the row. Radio
groups are exclusive by `group` atom; checking one unchecks and repaints
the previous holder (two glyphs). `onchange` fires after the state
settles. Surface: `checked` (get/set), `enabled`, `label` (get).

### 6.7 `input`

Wraps `apps/os88line.inc` — the caller-owned-block single-line editor
Telnet and the browser ship (SPEC.md §71.3). Caret blink via `WM_TIMER`
re-arm with the **static-caret fallback** where `WM_TIMER` answers CF=1
(kern_small). A keystroke letters ~2 cells ≈ 1.8 ms (the Note Pad
contract, SPEC.md §27.2). `onkey` per keystroke; `onchange` on Enter.
Surface: `text` (get/set ≤ 255, display window scrolls), `cols` (get),
`enabled`. Focus is the platform's: the frontmost window's keys go to the
armed input (click to arm; one armed input per card; Tab moves to the
next input in UISTREAM order).

**At most eight editable fields per bundle, over 512 bytes of text.**
`apps/os88line.inc` declares no storage at all — every routine takes a
block the CALLER owns, which is what lets one window have two — so the
runtime's blocks and their buffers come out of a fixed pool, assigned in
UISTREAM order at load. Eight blocks is eight full-width fields (`cols`
caps at 60) or twenty typical ones. A ninth is **painted normally and
refuses focus**: it is not a malformed bundle and not a pack error, because
the bound is the runtime's arithmetic and not the format's, and a form is
still readable when its last field cannot be typed in. It is stated here so
an app author meets a number rather than a mystery.

**A greyed field is drawn by the runtime's own painter and not by
`os88line_draw`**, which forces `CBLACK` for its frame and its text: a
disabled one would come out solid-framed with dithered letters, two halves
of one control disagreeing (SPEC.md §47 rule 2). The shared file has no
other caller that can grey a field; docs/plans/completed/WEAVE-PLAN.md §4.4.2
records why it is worked around here rather than fixed there.

### 6.8 `list`

One `font_run` per visible row; selection is an **XOR bar** — reversible,
1 call to move each way, so moving the selection is 2 calls ≈ 1.6 ms.
Scroll = one `GFX_SCROLL` + one exposed row ≈ 83–90 ms/line (the Part 5
contract row; a repaint would be 1.24 s on CGA), coalesced through
`OSAPI_EVQ_PENDING` with the browser's MAXSKIP bound of 4. **Plus the
thumb, when it moves**: `os88ui_sbmove` is three further calls, and it
draws NOTHING when the step is too small to shift the thumb — which on a
long list is most steps. So a scroll is 2 calls in the common case and 5
when the thumb translates; §14's row prices the common one.

**`rows` must be at least 3 for the list to be scrollable.** `os88ui_sbar`
places its two arrow-cell rules at `y1 + 10` and `y2 - 10` with no test that
the bar is tall enough for both, so a bar under 20 px crosses them and one
at 8 px puts an hline **outside its own rect**. A `<list rows="1">` or
`rows="2"` is legal by §3.3's 1–40 range and cannot carry a bar, so the
library draws none — which leaves a list that cannot be scrolled and does
not say why, and §47's rule is that a refusal is stated, never silent. The
packer therefore refuses `rows` below 3 on a list whose items can exceed
it, with §10.5's voice: `list rows="2": a scroll bar needs 3 rows (24 px);
os88ui_sbar's arrow cells are 10 px each`; docs/plans/completed/WEAVE-PLAN.md §4.4.1
records the shared bar's missing bound. Items are
fixed at pack (§2.6.1), text mutable. `onselect` on selection change
(click or arrow keys). Surface: `sel` (get/set index, −1 none),
`set(i, s)` / `get(i)` (CALLM; set repaints that row), `rows` (get).

### 6.9 `grid` — the spreadsheet component

**The flagship.** Dense cell store per §5.6; painter is the band composer
(`wband.inc`, the rcband shape): each visible row is composed as a 1bpp
band in RAM — column rules and the selection frame drawn INTO the band for
zero extra gfx calls — and emitted as **ONE `gfx_blit1` per CHANGED row**.

Prices, from Set 68's constants:

| interaction | cost |
|---|---|
| edit one cell | recompose + blit 1 row ≈ 3–5 ms |
| move the selection | 2 recomposed rows ≈ 5–10 ms, or 2 XOR rects ≈ 1.6 ms on the fast path |
| one 80-cell row | 14.7 ms (vs `font_run`'s ~60) |
| full visible page, 20 rows | ≈ 290 ms (vs ~1.4 s via font_run) |
| scroll one row | 1 `GFX_SCROLL` + 1 composed row ≈ 90–100 ms |

The formula bar is a library-wired `input` bound to the grid: clicking a
cell loads its source (formula text or value) into the bar; Enter commits,
recompiles the formula **with the resident in-grid compiler** (§6.9.2 —
resident because commit is a keystroke-path action and overlay calls are
refusable), and triggers §5.5's recalc. Column headers
A.. and row numbers compose into the same bands.

Events: `onselect(row, col)`, `onedit(row, col)`, `oncalc(changed)`.
Surface: `cell(r,c)` (CALLM → int, §5.2's truncation), `setCell(r,c,v)`
(int or string), `recalc()`, `select(r,c)`, `clear()` (empties every
non-formula cell), `selrow`/`selcol` (get), `rows`/`cols` (get).
Row/col arguments are 1-based in WJS and FX alike.

#### 6.9.1 What the grid looks like, cell by cell

Pinned, because `weavegrid` (§12.3) diffs the machine's picture against
`weavesim --render`'s and a picture that is not pinned is not a diff. The
component's rect from the walk is `w` cells by `h` rows of 8 px. Inside it:

| rows | band |
|---|---|
| 0..1 | the **formula bar** — an `os88line` field spanning all `w` cells, the same editor an `<input>` is (§6.7), out of the same eight-block pool |
| 2 | the **column header** band |
| 3..h−1 | the **data** bands, one grid row each |

```
WG_GUT  = 4 cells      the row-number gutter
WG_COLW = 8 cells      every data column, fixed
VC = max(1, min(cols, (w - WG_GUT) / WG_COLW))     visible columns
VR = max(0, min(rows, h - 3))                      visible rows
```

The column width is **fixed at 8 cells and not fitted to the content**. A
fitted width would have to be recomputed whenever any cell in the column
changed, which turns a one-cell edit — §14's one-blit row — into a re-compose
of every band; and the two implementations would have to fit identically or
the diff is noise. Eight cells is seven characters and a separator, which
holds `-32768` and `#DIV0` whole.

Each band is composed left to right as exactly `w` cells of text and emitted
as ONE `GFX_BLIT1`:

```
header band:  WG_GUT spaces, then per visible column c:
                3 spaces, the column letter 'A'+(left+c), 4 spaces
              ...and the WHOLE band is drawn INVERTED (ink and paper
              swapped). Inverting costs nothing here - the band is bytes in
              RAM and the composer complements them - and it is the only
              chrome the grid has
data band r:  the 1-based grid row number, right-justified in 3 cells, then
              one space; then per visible column c: the cell's display
              string (5.2.1) clipped to WG_COLW-1 characters and justified
              LEFT for a label, RIGHT for a number, an empty cell or an
              error value, then one space
```

Cells past `WG_GUT + VC × WG_COLW` are blank. Rows and columns scroll: `top`
and `left` are the first visible grid row and column, both 0-based, and both
move only far enough to keep the selection visible (§6.9.4).

**The selected cell is drawn INVERTED** — its `WG_COLW` cells within its data
band. A selection move whose two cells are both on screen is **2 XOR rects**
over exactly those cell spans (§14's row, ~1.5 ms); a move that scrolls
re-composes. The two agree by construction: XOR-ing an inverted cell restores
it and XOR-ing a plain one inverts it, so the incremental path lands on the
same pixels a full re-compose would — which is precisely what `weavegrid`'s
tpdraw identity asserts.

**A one-row scroll is one `GFX_SCROLL` plus one composed band**; any other
step re-composes every visible band. That is §6.8's list rule with the same
arithmetic behind it and the same end-stop refusal: a scroll that would move
nothing draws nothing at all.

#### 6.9.2 The resident formula compiler

§9.4 says the runtime never parses text. This is the one carve-out, it is
named there too, and it is **the whole of §5.1's grammar and not a subset**.

Two grammars for one language is the drift §11's byte-identity rule exists to
prevent, said about a language instead of about a file: a subset would let a
formula pack on the host, load on the machine, and refuse the moment its
author clicked its cell to look at it. So the resident compiler is §5.1's
recursive descent emitting §5.3's RPN, with §5.3's depth cap and §5.4's
function set, and its output for a given source is the same bytes
`weavesim --pack` would have written for it.

It lives in the **overlay** (§1.2.1) with the rest of the commit. What that
costs, stated: with the overlay unfetchable **no bundle opens at all**
(§1.2.1), and once fetched it stays until the instance closes, so a grid on
screen has its compiler. The refusal arm stays anyway, in the shape every
tenant keeps (§1.2.1): it answers with the sentence naming the overlay, the
bar keeps the text, and nothing is committed.
Its refusals are §10.5's, reduced to one line: the runtime has no file and no
line number to name, so the toast reads `Formula: <message>` with §10.5's own
message text, and the bar keeps the text the user typed so it can be fixed
rather than retyped.

#### 6.9.3 What Enter commits

The bar's text is classified in this order, and the order is the contract:

1. **empty** (no non-space character) → the cell becomes empty (kind 0);
2. **begins with `=`** → §6.9.2 compiles the rest; on success the cell
   becomes a runtime formula (§5.6 kind 6), on a refusal **nothing is
   committed** and the message is shown;
3. **parses whole as a §5.1 `number`** (optional `-`, digits, optional `.`
   and digits, nothing else) → a numeric cell: kind 1 when the value is a
   whole number in signed 16-bit range, kind 2 otherwise;
4. **anything else** → a label (kind 5, copied into the pool).

Then `onedit(row, col)` is enqueued and §5.5's recalculation is triggered.
The classification is tried in that order and never re-tried: `=` first means
a formula is never mistaken for a label, and the number test before the label
means `12` is twelve and not the word.

Loading the bar is the same rule run backwards — a formula shows as `=` plus
its source, a number as its §5.2.1 display, a label as its text, an empty
cell as nothing. **The source of a BUNDLE formula (§5.6 kind 4) cannot be
shown**: the bundle carries compiled RPN and no formula text (§2.9), and
decompiling RPN to source would be a third implementation of §5.1 to keep in
step. It loads as `=?` — the cell's own answer to "what is in you" when the
honest answer is "a formula this machine cannot spell". Committing over it
replaces it, which is the operation the user was reaching for.

#### 6.9.4 Selection, keys and scrolling

- A click in a data band moves the selection to that cell, loads the bar
  (§6.9.3) and does **not** arm the bar; a click in the formula bar arms it;
  a click in the header band or the gutter does nothing.
- The four arrow keys move the selection by one cell when the grid was the
  last component clicked and the bar is not armed. They scroll `top`/`left`
  by the minimum needed to keep the new cell visible.
- Enter commits (§6.9.3). Escape reloads the bar from the selected cell,
  which is the cancel.
- Every selection move — click, arrow key or `select()` — enqueues
  `onselect(row, col)`, 1-based, exactly once.

### 6.10 `canvas` + `sprite` — the game component

The arkanoid precedent, componentized. The canvas owns an offscreen 1bpp
buffer in its claim (§2.2's canvas KB; a 240×120 buffer is 3,600 bytes).
**The worker task** is hired at `start()` and released at `stop()` (spawn
refusal is normal and degrades to a refused `start()` — script error with
the sentence). Per frame (~18 fps: the worker sleeps `max(1,
round(18.2/fps))` ticks):

1. Move sprites by native per-axis velocities with **sub-pixel
   remainders** — `vx`/`vy` are in 1/16-px per frame (16 = 1 px/frame),
   the arkanoid technique.
2. Bounce on `walls` edges (negate the component, emit `onwall`); a
   sprite fully out an open edge stops and emits `onscore` **once, and is
   re-armed the frame it is no longer fully out of any open edge**
   (§6.10.1).
3. AABB collision over shown sprites (≤ 16 per canvas; pairs emit
   `oncollide` once per contact, re-armed on separation — **and a pair
   either of whose sprites is not `shown` counts as separated**, §6.10.1).
4. Compose background + sprites into the buffer via §2.11's AND/OR masks
   — transparency is legal HERE because it happens in RAM; the
   no-masked-blit constraint binds gfx calls only.
5. Emit one `GFX_BLIT1` per dirty 8-aligned band run: a two-sprite frame
   is 2–4 blits ≈ 2–5 ms, comfortably inside the 55 ms frame — honouring
   obscured/clip as a worker must (SPEC.md §20.6).
6. Poll `OSAPI_KEY_DOWN` (SPEC.md §9.7's held-key API) and enqueue
   `onkey` transitions; emit tones with `SND_TONE` (worker-legal, never
   channel 8).
7. Every `tick` frames, enqueue `ontick`.

**The game loop never executes a bytecode op.** JS sees discrete events
only. Where `GFX_BLIT1` is refused (kern_small), `WABF_CANVAS` already
refused the bundle at load (§10.2).

Surface — canvas: `start(fps)` (fps 1–18), `stop()`; sprite: `x`, `y`
(px, get/set), `vx`, `vy` (1/16-px per frame, get/set), `frame` (get/set,
0-based, < frame count), `shown` (get/set). Writes from JS land between
frames (the worker reads sprite state once per frame from the shared
records in the canvas claim; a single word each, no tearing on an 8086
word write).

**Where the code lives.** Steps 1–7 above are `WEAVE.WSM` (§1.2.2) —
`apps/weave/wspr.inc` (the composer) and `apps/weave/wwork.inc` (the loop),
assembled into a second, resident segment because every one of them runs on
the worker and SPEC.md §73.14's overlay refuses a worker at its first
instruction. The resident package keeps only the seams: the worker
trampoline `OSAPI_TASK_SPAWN` requires (its entry must be inside the
package's own region, SPEC.md §20.6), the far-call stub, the paint arm, the
native surface's two arms, and the drain (§6.10.6).

#### 6.10.1 The frame, normative and exact

`tools/weavesim.py`'s `canvas_frame()` is the model and the 8086 agrees with
it operation for operation. It is written out here because a differential
that disagrees by one pixel on a negative coordinate is a defect nobody can
localise from the diff alone.

Let `W` = `record w × 8` and `H` = `record h × 8` — **the record's bytes, not
the WML `h`**, which the packer already rounded up (§2.5). Each sprite keeps
`px16`/`py16`, its position in 1/16 px, seeded `x×16`/`y×16` at open and
re-seeded on any write to `x` or `y` from script (which therefore **discards
the sub-pixel remainder**).

```
frame += 1
for each sprite, in UISTREAM order:
    if not shown: skip it entirely           ; no move, no wall, no score,
                                             ; and not a collision candidate
    px16 += vx ;  py16 += vy
    x = px16 >> 4 ;  y = py16 >> 4           ; ARITHMETIC shift: floor, not
                                             ; truncation toward zero
    hitT = y < 0 ; hitB = y + ph > H         ; ALL FOUR taken here, from the
    hitL = x < 0 ; hitR = x + pw > W         ; position after the move
    outedge = none
    for edge in (T, B, L, R):                ; all four, in this order, no break
        if not hit<edge>: continue
        if walls has this edge:
            T: py16 = -py16
            B: py16 = 2*(H - ph)*16 - py16
            L: px16 = -px16
            R: px16 = 2*(W - pw)*16 - px16
            negate vy (T,B) or vx (L,R)
            x = px16 >> 4 ;  y = py16 >> 4   ; the next edge's `out` sees these
            emit onwall(sprite, edge)
        else if outedge is none:
            out = (T: y + ph < 0) (B: y > H) (L: x + pw < 0) (R: x > W)
            if out: outedge = edge
    if outedge is none:      scored = 0
    else if not scored:      scored = 1 ; vx = vy = 0
                             emit onscore(sprite, outedge)
for each pair i<j of SHOWN sprites, in UISTREAM order:
    overlap = ax < bx+bpw and bx < ax+apw and ay < by+bph and by < ay+aph
    if overlap and not in contact:  mark contact ; emit oncollide(A, B)
    if not overlap:                 clear contact
if tick and frame mod tick == 0:  emit ontick(frame AND 0xFFFF)
```

Six things an implementer would otherwise guess, each of which changes an
answer:

- **`>> 4` is arithmetic.** `-17 >> 4` is −2, and `-17 / 16` truncating is
  −1. Every negative sprite position diverges by a pixel otherwise. On the
  8086 that is four `sar`s and never an `idiv`.
- **Edge order is T, B, L, R with no early exit**, so a sprite in a corner
  bounces twice and emits two `onwall` records in one frame. The four `hit`
  tests are all taken **before any bounce**, from the position the move left,
  and are not re-derived as the loop proceeds; `x`/`y` ARE recomputed after
  each bounce, so the `out` test of a later open edge sees the bounced
  position. Both halves are the model's and both are load-bearing at high
  velocity.
- **The far edges use `>` and not `>=`**: a sprite exactly flush with the
  right edge (`x + pw == W`) has not hit it.
- **All four AABB comparisons are strict `<`**: touching edges do not
  collide.
- **`walls` bits are T=1, B=2, L=4, R=8** — `1 << "TBLR".index(c)`, and not
  the more usual LRTB. Absent attribute means all four (0xF), supplied by the
  reader and never by the packer.
- **`onwall` fires on every frame the sprite is out of bounds on a walled
  edge**, not only on the transition. The bounce normally puts it back
  inside, so that is once; a velocity larger than twice the clearance can
  oscillate, and that is the app's arithmetic, not the runtime's.

**The two re-arms are part of the contract.** An event that fires "once
per contact" needs a definition of *leaving* the contact: `scored` clears
the frame the sprite is no longer fully out of **any** open edge — decided
after the whole edge loop rather than inside it, so the answer does not
depend on which edge was examined last — and a contact clears when the pair
stops overlapping **or either sprite stops being shown**, which means the
AABB pass walks every sprite pair and not only the shown ones. Without the
first, PONG scores exactly one goal per launch; without the second, a sprite
hidden mid-contact can never collide again.

**The frame clock.** `start(fps)` takes fps 1–18 (anything else is the
`start(%s): fps is 1..18.` script error, §10.6.1), sets
`sleep = max(1, round(18.2 / fps))` — 1→18, 2→9, 3→6, 4→5, 5→4, 6→3, 7→3,
8→2, 9..12→2, 13..18→1 — and resets the phase counter but **not** the frame
counter. `stop()` releases the loop. The worker task itself is hired once,
at open, and parked rather than killed between `stop()` and the next
`start()`: SPEC.md §20.6 rule 2 has no un-spawn, and a worker that exited
would leak the instance record for the session.

#### 6.10.2 Composition and the dirty bands

There is **no oracle for this half** — `weavesim` models the semantics and
deliberately not the pixels — so the rules are normative here and the gate is
`weavegame`'s counted blits (§12.3), never a golden picture.

The canvas claim holds one 1bpp buffer, `stride = W/8` bytes a row, `H` rows,
in the **framebuffer's own polarity — 1 is a LIT pixel** (SPEC.md §5.4.2), so
paper is 0xFF and ink is 0. §2.11's sprite images are packed the OTHER way up
(1 = ink), and the composition complements them on the way in: 2.11's

```
dst = (dst AND mask) OR image        ...in the sprite's polarity
dst = (dst OR coverage) AND NOT image   ...in the buffer's, where coverage
                                            is NOT(mask)
```

Those are the same statement, and the second is the one the machine executes.

**It is not done with `GFX_BLIT1_PEN`.** The obvious reconciliation is to
leave the buffer in §2.11's polarity and set the pen to ink = `CBLACK`,
paper = `CWHITE`; written that way, PONG comes up on CGA as a black field
with white paddles. SPEC.md §5.4.2.2: **on 1bpp the pen is not read.** A set
band bit is lit and nothing a package does changes that — the pen is the VGA
path's, where the colours really are a mapping — and two adapters of three
are 1bpp (SPEC.md §39). The complemented composition needs the same number of
instructions, works with the DEFAULT pen on all three, and is what
`apps/weave/wband.inc` already does when it composes `glyph XOR 0xFF`.

**That same fact is why §6.10.7's palette is safe.** The buffer is already
the way up all three adapters want, so a pen adds a mapping on the one
adapter that has one and is ignored — not reduced, not dithered, *ignored* —
on the two that do not. That is why the palette is spelled as a pen over an
unchanged buffer rather than as a second buffer with a depth.

A **band** is eight pixel rows of the buffer, 8-aligned to the buffer's own
top: band *k* covers rows `8k .. 8k+7`, and there are `H/8` of them (`H` is a
multiple of 8 by §2.5's rounding, so the last band is whole). Per frame:

1. **Mark.** A sprite is *moved* if its `x`, `y`, `frame` or `shown` differs
   from what was last composed. For each moved sprite, mark every band its
   OLD rect touched and every band its NEW rect touches. Nothing else is
   marked; a still sprite on a still background costs nothing.
2. **Compose.** For each maximal RUN of consecutive marked bands: clear the
   run's rows to paper, then, for each shown sprite whose rect intersects the
   run, in UISTREAM order, apply §2.11's rule byte by byte —
   `dst = (dst AND mask) OR image` — clipped to the buffer's rectangle. A
   sprite at a negative `x` or past the right edge is clipped in **whole
   bytes**: partial columns of a byte are not split, because `w` is a
   multiple of 8 and a sprite's width is a whole number of bytes, so a sprite
   at an `x` that is not a multiple of 8 is shifted into place a byte at a
   time as it is composed.
3. **Emit.** One `GFX_BLIT1` per run: `ES:SI` = the run's first byte,
   `BP` = the stride, `AX` = the canvas's screen x, `BX` = its screen y plus
   `8 × first band`, `CX` = `W`, `DX` = `8 × band count`. x and `CX` are
   multiples of 8 by construction (§3.3 requires `w` to be, and §7.1.2 puts
   the content origin on a multiple of 8). **A canvas with a palette splits
   that run into colour SPANS and emits one call per span (§6.10.7); a
   canvas without one — which is every bundle packed before §6.10.7 existed,
   and every bundle at all on a 1bpp adapter — takes this path exactly as
   written.**

The background is **paper** and there is no background art in v1 — a bundle
that wants one draws it with sprites. Step 2's clear-then-compose writes each
byte of a run exactly once for the background plus once per covering sprite,
never twice for the same reason, and the run is put on the glass in one call:
PERFORMANCE.md's two rules, applied to a frame.

**The count is the budget.** §14 prices a two-sprite frame at 2–4 calls and
~2–5 ms. One moving sprite whose old and new rects share a band is **one**
call; one that has moved clear of its old rect is two. PONG's three sprites
with a still paddle and a still wall are one or two calls a frame, and
`weavegame` reads the module's own `blits` and `frames` counters and prints
the quotient — a counted number, not a felt one.

**`GFX_BLIT1` refusal has no second path here and does not need one.**
Everywhere else in this runtime a refused blit letters the row instead
(§6.9.1); a canvas cannot, and does not have to, because `WABF_CANVAS`
already refused the whole bundle at load on the one kernel that lacks the
body (§10.2). A refusal after that is the clip answering, which the worker
has already tested.

#### 6.10.3 The module's verbs

`WEAVE.WSM` is entered by a far call to `seg:8` (§1.2.2) with `AL` = the
verb. `DS` is the caller's on entry and is the caller's on return; the module
switches `DS` to the canvas claim inside a body and puts it back. `ES` is
preserved. Verbs, pinned:

| `AL` | verb | in | out |
|---|---|---|---|
| 0 | `BIND` | `BX` = canvas claim seg, `CX` = bundle claim seg, `DX` = a 16-byte parameter block in the caller's `DS` (W, H, walls, tick, nspr, SPRITES offset, comp_id, **the palette word — the `paper` colour in the low byte, §6.10.7**) | `AX` = 1 bound |
| 1 | `SPRITE` | `BX` = sprite index, `CL` = the record's field id (`WSMF_*`), `DX` = the value; `AH` = 0 read / 1 write | `AX` = the value read, or 1/0 for a write accepted/refused |
| 2 | `START` | `BX` = fps 1..18, `CX` = the window pointer | `AX` = 1 running, 0 = fps out of range |
| 3 | `STOP` | — | `AX` = 1 once the worker has acknowledged |
| 4 | `PAINT` | `BX` = screen x, `CX` = screen y; the gfx lock is HELD by the caller and the clip is armed | `AX` = blits emitted |
| 5 | `DRAIN` | `DX` = a 4-word record block in the caller's `DS` | `AX` = 1 a record was written, 0 the ring is empty |
| 6 | `UNBIND` | — | `AX` = 1 |
| 7 | `WORKER` | — | never returns (SPEC.md §20.6 rule 2) |
| 8 | `PLACE` | `BX` = the canvas's cell x in the content grid, `CX` = its cell y | `AX` = 1. The UI task writes it at every layout; the worker adds it to `OSAPI_WM_CONTENT`'s answer, so a dragged window is right on the next frame and not the next paint |

Verb 7 is reached from the resident trampoline `OSAPI_TASK_SPAWN` was given,
which is a near label in the package's own image because the kernel's
ownership fence requires one (SPEC.md §20.6). Everything after that first
instruction is the module's.

#### 6.10.4 The canvas claim, byte by byte

KB-aligned, movable (§1.2.6), zeroed at birth. `nspr` is the number of `<sprite>`
records inside the canvas, 0–16.

```
+0000   16 bytes   the canvas header
   +0   word       W, pixels (record w x 8)
   +2   word       H, pixels (record h x 8)
   +4   word       walls (T=1 B=2 L=4 R=8)
   +6   word       tick (0 = no ontick)
   +8   word       nspr
   +10  word       stride = W/8
   +12  word       the buffer's offset in this claim
   +14  word       the CANVAS's own comp_id (a sprite's is this + 1 + its
                   index: ids are UISTREAM order and a sprite follows its
                   canvas directly, 2.5)
+0010   24 x nspr  the sprite records, in UISTREAM order
   +0   word       px16, signed         +12  byte  pw, the sprite's px width
   +2   word       py16, signed         +13  byte  ph, its px height
   +4   word       x, signed            +14  byte  wb, its width in BYTES
   +6   word       y, signed            +15  byte  nframes
   +8   word       vx, signed           +16  word  data offset in SPRITES
   +10  word       vy, signed           +18  word  ox, last composed x
                                        +20  word  oy, last composed y
                                        +22  byte  flags: 1 shown, 2 scored,
                                                   4 was shown, 8 dirty;
                                                   bits 4-7 are the sprite's
                                                   COLOUR (6.10.7)
                                        +23  byte  frame | (last composed
                                                   frame << 4)
+          the 1bpp buffer, stride x H bytes
```

**The colour is four bits of the flags byte and not a twenty-fifth byte**:
the record is 24 bytes and every one is spoken for, growing it moves the
buffer for every sprite count, and every site that writes the flags byte
already writes through a mask (`wsm_composed` clears `WASSH|DIRTY` and sets
`WASSH`; `wsm_markspr` and the AABB pass only test). A colour is 0–15 and a
nibble holds one exactly.

**The claim's size is derived and the packer computes it from the same
numbers** — the ROUNDED `H`, never the WML `h`:

```
need     = 16 + 24 x nspr + (W/8) x H
canvasKB = min(8, max(2, ceil(need / 1024)))
```

PONG's `(240/8)×120 + 16 + 72 = 3,688` is 4KB; the largest legal canvas,
320×160 with sixteen sprites, is `16 + 384 + 6,400 = 6,800` → 7KB, inside the
8 the header byte allows.

#### 6.10.5 The key poll

Step 6 polls `OSAPI_KEY_DOWN` (SPEC.md §9.7) for a **pinned set of 37 keys —
`a`–`z`, `0`–`9` and space** — and stages an `onkey` record for every key
whose state differs from the previous frame's: `data1` = the lower-case
ASCII, `data2` = 1 down / 0 up.

The set is pinned rather than derived because §3.4 gives a canvas's `onkey`
one ASCII word and one up/down word and **no scan code** — so a key with no
ASCII meaning would arrive as `onkey(0, 1)` and no handler could tell which
one it was. Arrows, Enter and Escape are therefore deliberately absent, and
adding a scan-code word to the record is a v2 item (§13.2), not a defaulted
guess. PONG steers on `a` and `z` for exactly this reason.

**The cost, counted:** 37 far calls at SPEC.md §7's 46.7 µs is **1.7 ms of a
55 ms frame, 3%** — against ~756 µs for a single primitive, so the poll is
worth two blits and buys the one fact int 16h cannot give (SPEC.md §9.7: a
typematic repeat is byte-identical to a fresh press). Asking is what arms the
map, so the first frame after `start()` always reads every key up; a key
already held then is not seen until it is pressed again, which is that
slot's own documented cost.

#### 6.10.6 The staging ring — the worker's half of the handshake

**A worker may not write the VM's event ring.** `wvm_enq` runs with `DS` on
the VM claim, the ring's head and count are two words with no lock, and
SPEC.md §20.6 rule 3 forbids a worker to take one — so the worker stages and
the UI task commits, which is `apps/ftpd`'s shape (SPEC.md §77) said about
frames instead of about bytes.

The staging ring is **32 slots of 6 bytes** (comp, atom, data1, data2) in
the module's own state block, with a head byte written only by the UI task
and a tail byte written only by the worker — head == tail is empty, so 31
slots are usable. The worker appends; after a frame that appended anything it
posts `OSAPI_WM_WAKE`, which is ISR- and worker-safe and takes no lock
(`apps/os88api.inc`). The UI task drains it at the top of its wake handler,
before the slice, one record at a time through verb 5, and hands each to the
existing `wvm_enq` — so **the whole of §4.9's policy is applied once, by the
VM core, where it already lives**.

The staging ring's own policy is therefore only what is needed to lose
nothing between the frame and the drain:

- **`ontick` collapses to one** (§4.9 rule 3), by a pending flag rather than
  by a scan: at most one `ontick` is ever staged. **The flag is set by the
  worker when it stages an `ontick` and cleared by the UI task when the drain
  (verb 5) hands that record on** — the same one-writer-per-byte discipline
  as head and tail; a worker that sets it again between the drain's read and
  its clear loses one `ontick`, which is the collapse the rule allows. A
  module that clears the flag only at bind, `stop()` and unbind delivers
  exactly ONE `ontick` per `start()`, which is why `weavegame` asserts that
  PONG's computer paddle (steered from `ontick`) MOVED.
- **A full ring receiving a key drops the oldest non-key record** (§4.9 rule
  4's shape) and appends the key; **a ring genuinely full of keys answers
  with the BEL** — `OSAPI_SND_TONE`, the one worker-legal voice (§8.4,
  §9.11) — and refuses the key, which is §4.9 rule 5 emitted from the only
  task that can see the overflow.
- **Any other record arriving on a full ring is dropped and counted.** The
  counter (`WSS_OVF`) is in the state block and `weavegame` reads it: input
  overrun is one of the three defects no emulator shows (CLAUDE.md), so it is
  instrumented rather than hoped about. Thirty-one records is more than four
  frames of the worst legal frame (sixteen sprites, two wall bounces each),
  against a drain that runs at every wake.

`stop()` and the close/reload path both drain to empty and clear the pending
flag, so a stale record cannot arrive against the next bundle's components.

#### 6.10.7 The palette — colour, as a pen over the same buffer

**The buffer does not change, the composition does not change, and the
dirty-band arithmetic does not change.** All that is added is *which two
colours a band's set and clear bits mean*, which SPEC.md §5.4.2.2 makes a
register pair rather than a picture. §9.2.1 is the amendment this realises
and has the reasoning; this section is the mechanism.

**The vocabulary, and it is closed.** Three attributes, sixteen names, no
numbers:

| where | attribute | default |
|---|---|---|
| `<canvas>` | `paper` | `white` — the background |
| `<canvas>` | `ink` | `black` — every sprite that does not say otherwise |
| `<sprite>` | `color` | the canvas's `ink` |

```
black  blue      green      cyan     red      magenta      brown  lightgray
0      1         2          3        4        5            6      7
darkgray lightblue lightgreen lightcyan lightred lightmagenta yellow white
8        9         10         11        12       13           14     15
```

These are SPEC.md §3's own sixteen and the same order (`CBLACK`…`CWHITE`);
a name outside the list is a pack error naming the list (§10.5). Numbers are
not accepted — the discovery that `color="4"` means red belongs to the
person writing the WML, not to the person reading it.

**Which register gets which.** The buffer is the framebuffer's way up
(§6.10.2): a SET bit is the background and a CLEAR bit is a sprite's ink. So

```
gfx_blit1_pen   AL = ink   (a SET band bit)   = the canvas's `paper` colour
                AH = paper (a CLEAR one)      = this span's sprite colour
```

The names cross over, and they cross over because the buffer's polarity is
the one §6.10.2 chose for a reason it explains at length. An implementation
that "fixes" the naming by turning the buffer over reintroduces §6.10.2's
defect exactly.

##### The colour map, and the span walk

A span is a **byte-column range of one dirty band run**, and the runs
themselves are unchanged. Per run, after §6.10.2's step 2 has composed it:

```
if not colored:                          ; the whole of 6.10.7's cost, absent
    emit the run as 6.10.2 step 3 writes it, with no pen call at all
else:
    col[0 .. stride-1] = NEUTRAL         ; NEUTRAL is "no sprite reaches this
                                         ; byte column in these rows"
    for each sprite, in UISTREAM order:
        if not shown: continue
        if its rect does not intersect rows r0..r1: continue
        c0 = max(0, x >> 3)              ; ARITHMETIC shift, as everywhere
        c1 = min(stride-1, (x + pw - 1) >> 3)
        if c0 > c1: continue
        col[c0 .. c1] = this sprite's colour      ; LAST writer wins
    cur = NONE ; start = 0
    for j in 0 .. stride-1:
        if col[j] is NEUTRAL: continue   ; absorbs into the span to its LEFT
        if cur is NONE: cur = col[j] ; continue
        if col[j] == cur: continue
        emit span [start, j) in colour cur ; start = j ; cur = col[j]
    emit span [start, stride) in colour (cur is NONE ? BLACK : cur)
```

and a span `[a, b)` is one `GFX_BLIT1_PEN` followed by one `GFX_BLIT1` with
`ES:SI` = the run's first byte **plus a**, `AX` = the canvas's screen x
**plus 8a**, `CX` = `8 × (b - a)`, and `BP`, `BX`, `DX` exactly §6.10.2's.
`BP` is still the buffer's stride, which is what lets a narrower blit walk
the same rows.

**Five things an implementer would otherwise guess:**

- **A run no sprite reaches is blitted in BLACK, and the constant is pinned
  rather than chosen.** Every bit of such a run is paper, so the ink cannot
  show and any colour would draw the same picture — which is exactly why both
  implementations have to name the *same* arbitrary one or the differential
  becomes a coin toss (`col-empty` is the case, §12.1.3). `black` is the one
  colour legal against every paper, 0 being a subset of all sixteen, so it is
  the choice that can never meet §5.4.2.2's fourth refusal either.
- **A NEUTRAL column is provably free to merge.** Every bit of it is set —
  no sprite reaches it, and step 2 cleared the run to paper — so the pen's
  *ink* half is the only colour those bytes can take and it is the same in
  every span. Merging changes no pixel; it is what keeps PONG at one call a
  frame while its ball is clear of the paddles.
- **A byte column two differently-coloured sprites share takes the LAST
  one's colour**, in UISTREAM order — the same order step 2 composes in, so
  the column's colour is the colour of the sprite whose pixels are on top.
  In PONG that is two frames of contact in which the ball's overlapping byte
  column wears the paddle's colour, and it is stated rather than fixed: the
  alternative is a second pass over the same pixels, which is
  PERFORMANCE.md's double-draw flash bought with a colour.
- **`colored` is a fact the LOAD PATH decides, once.** It is true when the
  canvas's `paper` is not `white`, or any sprite's effective colour is not
  `black` — and it is **false on any 1bpp adapter, whatever the bundle
  says**, because the load path does not read the three props there at all.
  So CGA and Hercules take §6.10.2 step 3 unchanged: the same runs, the same
  count, the same pixels, and not one `GFX_BLIT1_PEN` call. That is the
  strongest form of "degrades to exactly today's picture" available — it is
  not a degradation, it is the same code.
- **The pen dies with the gfx lock** (SPEC.md §5.4.2.2), and the composer
  holds the lock for the whole flush, so the last span's pen would still be
  armed when the flush returns. A coloured flush therefore **restores
  `CWHITE`/`CBLACK` before it returns** — one extra call a frame, 46.7 µs —
  because `WSMV_PAINT` runs inside a paint callback whose other components
  are lettered after it, and `apps/weave/wband.inc` puts down bands too.

##### The pair that cannot be drawn, refused at pack

SPEC.md §5.4.2.2's fourth refusal: `GFX_BLIT1` answers `CF = 1` for a pair
whose two colours share no plane in either direction — `ink & ~paper` and
`~ink & paper` both non-empty. In this section's terms the pair is
(`paper` colour, some ink colour), so the legal condition is

```
paper ⊆ ink   or   ink ⊆ paper        (as 4-bit plane sets)
```

`white` paper is legal against all sixteen inks (everything is a subset of
15) and so is `black` paper (0 is a subset of everything), which is why the
two palettes anyone actually writes never meet this. `blue` paper with `red`
sprites does: 1 and 4 share no plane either way. **The packer computes it for
every (paper, ink) and (paper, sprite colour) pair in the bundle and refuses
with §10.5's sentence** — a run-time refusal here would be a band that
silently does not arrive, which §6.10.2 says the canvas has no second path
for.

The VALIDATOR's share of this is smaller and is the one a hostile `.WAB`
needs: §10.4's `property range`, over the three atoms, `0..15`. It does not
re-derive the pair — that is the packer's arithmetic and a hand-edited
bundle carrying an illegal pair draws its band in whatever pair the previous
call left, a colour defect and never a memory one — but a colour outside the
sixteen is refused out loud rather than quietly clamped, which is what the
load path's own mask would otherwise do.

##### The count, which is the budget

One call per span, and the span count per run is bounded by the sprites that
reach it: **at most `2n + 1` for `n` coloured shown sprites in the run**, and
exactly **1** when they all share a colour, when only one of them is in the
run, or when the canvas is uncoloured. Two readings of PONG, of different
windows:

| PONG | calls a frame |
|---|---|
| the MODEL, 400-frame rally, uncoloured or **any 1bpp adapter** | 1.005 (398 frames of 1, 2 frames of 2) |
| the MODEL, 400-frame rally, coloured, VGA | **2.040** (193 frames of 1, 205 of 3, 2 of 4) |
| the MACHINE (`weavegame`, ~19 frames after Serve), `os8088_5150_cga_gla`, palette OFF | 18–19 blits in 18–19 frames, **0.95–1.06** |
| the MACHINE, `os8088_xt_vga`, palette ON | 54–57 blits in 18–19 frames, **2.84–3.17** |

Half the model's coloured frames are 3 because PONG's ball serves at
`vy = 4` — a quarter of a pixel a frame — so it spends most of a rally level
with the paddles' rows, and a run holding all three sprites is
`[pad][ball][cpu]`. The machine's window is the frames right after Serve,
when the computer paddle moves every frame, so its bands are dirty anyway and
the palette's marginal cost is lower (+1.8 calls, ~1.35 ms of a 55 ms frame,
2.4%) while the absolute count is higher on both adapters. The machine's is
the number to quote about PONG; the model's is the one that isolates the
palette. Both are inside §14's two-sprite row (2–4) and `weavegame`'s
0.5–4.0.

**`weavegame` asserts the `colored` FLAG and not only the count**: `colored`
must be 1 on `vga` and 0 on every other adapter. A load path that skips
`ink` and `paper` on a 1bpp adapter but not `color` sets the sprite nibbles
anyway, raises the flag, and puts the composer on the span path on CGA —
the same picture, because the pen is not read there, at 2.84 calls a frame
against 1.06 — and no screenshot and no 0.5–4.0 assertion can see it.

**What would take the cost away, and why it is not done here**: a run is
emitted full width because a dirty BAND is full width, so a still paddle is
re-blitted whenever the ball's bands reach it. Narrowing a run to the byte
columns the moved sprites touched would put PONG back at about one call a
frame *and* cut the bytes on the wire — but it changes the uncoloured path
too, and §12.1.3's whole corpus with it. §13.2 carries it as a
dirty-rectangle change in its own right.

### 6.11 Menus

`<menu>`/`<item>` compile to §2.6.2's blob; WEAVE registers them through
`OSAPI_MENU_SET` (5 menus max — the kernel's own bar bound, SPEC.md
§12.2), and the kernel draws and tracks them; `MENU_DIS` greying is free
and SPEC.md §47-correct. An item fires `oncommand`. The kernel's own Close item
is not the app's.

**The runtime keeps ONE of the five and the app gets four**, which is the
arithmetic §3.2's "at most 5 `<menu>`s" has to be read against.
`MENU_APPMAX` is the bar's own bound and the runtime needs somewhere to put
File → Open, Reload and Bundle Info, and they are folded into one menu
named for the program (two pull-downs would leave an app three). A bundle
that declares a fifth menu gets its first four and a toast saying so — a menu that is silently absent is a command the
user cannot find and cannot ask about (SPEC.md §47: refuse out loud).

### 6.12 Cards

`app.go(card)` switches cards with **one full-card repaint**, priced and
shown as such (a text-heavy card is ~71 ms per 78-cell row of it — a full
CGA card can be a second; the cost is the model's and the spec says so).
The HyperCard model substitutes for navigation, dialogs and dynamic
layout at once; `hidden`/`shown` covers the rest — there is **no dynamic
component creation** (§9.9), which is what keeps layout §7's single walk.

---

## 7. The flow-walk layout algorithm

### 7.1 The cell grid

Layout runs on the 8×8 cell grid of the window's **content area**, whose
truth is the live screen (`[vid_w]`/`[vid_h]`/`[vid_stride]` — never the
VGA reference constants; SPEC.md §39). Let `CW` = content width in cells
and `CH` = content height in rows of 8 px, both floored and both derived in
§7.1.2 — the floor is not the only thing that comes off `CW`. Positions are
cell-grid coordinates, converted to pixels only at paint.

**Cell (0,0) IS the content origin.** WEAVE adds no inset of its own; a
component that wants breathing room asks for a `spacer` (§6.3). That is a
decision, not an omission — §7.1.2 is what it buys.

#### 7.1.1 The three adapters' `CW × CH`, and the arithmetic behind them

**WEAVE's window chrome is the browser's** (SPEC.md §71): an ordinary
resizable window, no toolbar and no status strip of its own, opened at
SPEC.md §11.95's **standard rect** — the whole desktop band. Everything the
three adapters differ by falls out of that one rect, so the numbers below
are derived and checkable rather than measured:

```
frame:   x = 0                       y = MBAR_H
         w = [vid_w]                 h = [vid_dock_y0] - MBAR_H - 1
content: width  = w                  (a window spanning the screen has
                                      NEITHER side border - SPEC.md 11.95.2
                                      for the left and 11.95.3 for the
                                      right - so wm_geom answers w, not
                                      w-1 and not w-2)
         height = h - (TITLE_H + 1)   (wm_geom, SPEC.md 11)
```

`MBAR_H` is 20 and `TITLE_H` 18 (`apps/os88api.inc`), `DOCK_H` is 24
(`kernel/dock.inc`) and `[vid_dock_y0]` is `[vid_h] - DOCK_H`
(`kernel/viddet.inc`) — **except on CGA, where the Dock is auto-hidden
(SPEC.md §30.6) and leaves only its one-row edge, so `[vid_dock_y0]` is
`[vid_h] - 1`**. The four subtractions on the height collapse to a constant
— `24 + 20 + 1 + 19 = 64`, and `1 + 20 + 1 + 19 = 41` on CGA — so:

```
CW = floor( [vid_w]       / 8)
CH = floor(([vid_h] - 64) / 8)      (CGA: floor(([vid_h] - 41) / 8))
```

The formula is the derivation; what binds is `[vid_dock_y0]`, which is
read, never assumed.

| adapter | screen | content px | `CW × CH` | wasted |
|---|---|---|---|---|
| CGA | 640×200 | 640 × 159 | **80 × 19** | 0 px × 7 px |
| Hercules | 720×348 | 720 × 284 | **90 × 35** | 0 px × 4 px |
| VGA mode 12h | 640×480 | 640 × 416 | **80 × 52** | 0 px × 0 px |

**`[vid_w]` and not `[vid_w] - 1`**: a window spanning the screen has
neither side border (SPEC.md §11.95.2 for the left, §11.95.3 for the right),
so `wm_geom` answers `w`. `tools/weavesim.py`'s `ADAPTERS` and
`tests/weavesmoke.py`'s frame model are the two other places this number is
written down, and all three say 80 / 90 / 80 (and 19 / 35 / 52 rows).

These are the grids `weavesim --render` prints and the 8086 must reproduce
exactly (§12). They are the **opening** grid and not a constant: a window
the user has resized re-runs the walk at whatever `CW × CH` it then has
(§7.4), and §7.4's 32×12 floor is what the family refuses to go below.
Nothing else in this document may hard-code 80, 90, 17, 35 or 52 — an
implementation that reads the numbers instead of the screen is wrong on two
adapters of three the moment either constant moves (SPEC.md §39).

#### 7.1.2 The content origin is rounded UP to a multiple of 8

**Binding, and it is a shipped defect class rather than a theory.**
`OSAPI_FONT_RUN`'s single-store fast path — the one that writes each cell
old-to-final in ONE store, so a run is never momentarily blank — requires
the pen on a multiple of 8 (SPEC.md §6.1). The walk emits cell coordinates
and converts to pixels only at paint, so cell column `c` is drawn at
`origin_x + 8c`: if `origin_x` is not ≡ 0 (mod 8) then **no component in
the family ever takes the fast path, at any window position, on any
adapter**, and every one of them draws the erase-then-letter pair instead
(PERFORMANCE.md Part 1).

That is exactly what happened to the line editor in the browser: it took its
pen from a content edge plus its caller's small inset, `WF_SNAP`
(SPEC.md §11.94) makes the content origin 8-aligned, and the pen sat at 6 mod
8 for every window position on every adapter. Measured on a cycle-accurate
5150/CGA with PERFORMANCE.md Part 3.1's instrument, a 26-character URL:
**one keystroke flashed 246 transient pixels** over ~18 cells, and a
backspace 437 over ~21.

So, at **layout** time and not at paint:

```
origin_x = (content_left + 7) & ~7      ; UP. Down would put the pen inside
                                        ; the frame (os88line_pen's reason)
origin_y = content_top                  ; y is NOT aligned - font_run's
                                        ; requirement is on x alone
CW       = (content_left + content_w - origin_x) / 8
CH       = content_h / 8
```

Three instructions, and the whole family is on the fast path by
construction. The round costs up to 7 px of width, which `CW` has already
taken off — the `os88line_cols` pattern, so nothing downstream of the walk
learns about it. On §7.1.1's standard rect `content_left` is 0 and the
round is a no-op, which is the point: it is the **general** case it exists
for — a window the user resized, one that opted out with `WF_NOSNAP`, a
secondary display where x = 0 is not a screen edge (SPEC.md §39.17.2), and
the window too wide to snap that SPEC.md §11.94 leaves unsnapped rather
than illegal.

### 7.2 The walk — normative and deterministic

One pass over the current card's REC_COMP records in UISTREAM order.
Sprites are skipped (they live inside their canvas). State: cursor `x`
(cells), row list; each row collects components left to right.

```
for each component C (hidden components still take part — hiding does not
                      reflow; that is what keeps hide/show 1-2 calls):
  w = C.w if C.w > 0 else natural width (§7.3), clamped to CW
  if C has CF_BREAK, or x > 0 and x + w > CW:
      close the current row; x = 0
      (closing an EMPTY row is a NO-OP: no row is emitted. A CF_BREAK on a
       card's first component, and a second CF_BREAK straight after one, are
       both already at the start of a new row and must not produce a
       zero-component row - a row has no height without a component in it,
       and an implementation that emits one has no max() to take)
  place C at column x in the current row; x += w + 1   (one gutter cell)
close the last row (the same no-op rule: an empty last row emits nothing)
for each row:
  row height = max component natural/declared height in the row
  align: slack = CW - (sum of widths + (n - 1))
         (n = the row's component count. A row of n components carries n-1
          gutters, NOT n: the gutter `x += w + 1` left after the last
          component is the space before a component that went to the next
          row, and is not part of this one. Slack is never negative - every
          width is clamped to CW and a row closes before a component would
          overflow it)
         ALIGN of the row's FIRST component: left -> 0 shift,
         center -> shift floor(slack/2), right -> shift slack
row tops stack from row 0 downward, one blank pixel row (not cell) between
rows is NOT inserted - rows abut; components shorter than their row
top-align within it
```

The walk is integer arithmetic over at most 250 records — microseconds on
the target — and **re-runs at open and at every resize** (no anchor
springs, no constraint solver, no baked positions; the three adapters have
three different `CW×CH`). Same inputs, same layout, on every
implementation — `weavesim --render` prints the cell rectangles and the
8086 must match them exactly (§12).

### 7.3 Natural sizes

| component | natural w (cells) | natural h (rows) |
|---|---|---|
| `label` | max(1, text length) | 1 |
| `text` | CW (full row) | max(1, wrapped row count at its width) |
| `rule` | CW | 1 |
| `box` | declared (required) | declared |
| `spacer` | declared | 1 |
| `meter` | 10 | 1 |
| `button` | label length + 2 | 2 |
| `check`/`radio` | label length + 2 | 2 |
| `input` | cols + 2 | 2 |
| `list` | max(1, longest item) + 3 (scroll bar) | rows |
| `grid` | CW | CH − consumed rows above, min 6 |
| `canvas` | w px / 8 | h px / 8 |

The **floor of 1** in three of those rows is not defensive rounding. A
component with no content still occupies one cell, so that it can be seen,
hit, and given content later from script. Without the floor an empty
`label` is 0 cells wide and §7.2's `x += w + 1` collapses it into its
neighbour's gutter — a component present in the display list, invisible on
the glass, and reachable by `.text` from WJS with nowhere to draw the
answer. The same reasoning gives `text` a height of at least one row and a
`list` of empty items a width of `1 + 3`.

`text` wrapping is greedy word wrap at cell granularity: break at spaces; a
word longer than the width hard-breaks. **The algorithm is normative here
rather than by reference** — `tools/htmsim.py`'s `wrap()` is its one host
implementation and the 8086 implements from this text, never from that
source. In: the component's text folded to ASCII (§3.1) and split at
whitespace into `words` in document order, and `width` = the component's
width in cells, at least 1. Out: a list of lines, whose count is the
natural height in the table above.

```
pending = ""                                ; the line being collected
1. for each `word`, in document order:
   a. while len(word) > width:              ; too long for ANY line: break it
        i.   if pending is not empty: emit pending; pending = ""
        ii.  emit the first `width` characters of word
        iii. word = what is left of word
   b. if pending is empty:
          pending = word
      else if len(pending) + 1 + len(word) <= width:
          pending = pending + " " + word
      else:
          emit pending; pending = word
2. if pending is not empty: emit pending
```

Three things the sentence above does not pin and an implementer would
otherwise have to guess:

- **On a hard break the pending line is emitted FIRST** (1.a.i), before the
  over-long word's leading `width` characters. The word starts a line of
  its own; it never continues the line already in hand, however much room
  that line had left.
- **The remainder becomes the new pending line** (1.a.iii feeding 1.b), not
  a line of its own — so the tail of a hard-broken word goes on collecting
  the words after it.
- **The remainder may be EMPTY**, when the word's length was an exact
  multiple of `width`. An empty `pending` is overwritten by the next word
  at 1.b and emits nothing at step 2, so such a word adds no blank line.

The separator written between two words on a line is one space, one cell
wide, whatever whitespace stood there in the source (§3.1 collapses it) —
and `len(pending) + 1 + len(word)` is the whole of the fit test. Identical
rule in weavesim and the 8086: the wrap is part of the layout contract, and
`--render` diffs it.

### 7.4 Resize, minimums, clipping

The window's minimum content size per adapter is the family's floor:
**32×12 cells**, asked through the platform's resize negotiation. Below
what the card needs, components clip against the content box through the
platform clip (`WM_CLIP`) — the walk never produces overlaps, and
clipping is the degradation, not reflow-below-minimum. A resize re-runs
the walk and repaints the card once (the resize is the user's own action;
the price is visible and honest).

---

## 8. Builtins and the app API surface

### 8.1 The builtin table

`BUILT b,argc` — indices pinned. Wrong argc is a pack error.

| b | name | signature | notes |
|---|---|---|---|
| 0 | `alert` | `alert(msg [, fn])` | §8.2 |
| 1 | `timer` | `timer(ticks, fn)` | §8.2 |
| 2 | `saveState` | `saveState()` → bool | §8.3 |
| 3 | `loadState` | `loadState()` → bool | §8.3 |
| 4 | `playSound` | `playSound(name)` | §8.4 |
| 5 | `tone` | `tone(freq, ticks)` | §8.4 |
| 6 | `str` | `str(v)` → string | int/bool/null/string → its text |
| 7 | `len` | `len(s)` → int | string or array |
| 8 | `substr` | `substr(s, start, len)` → string | 0-based; clamped to the string |
| 9 | `find` | `find(s, needle)` → int | first index, −1 if absent |
| 10 | `rand` | `rand(n)` → int | 0..n−1 from §8.1.1's LCG; n ≥ 1 |
| 11 | `array` | `array(n)` → array | legal only as a `var` initializer (§4.2) |

`str`, `len`, `substr`, `find`, `rand` and `array` are **pure**: they read
and write nothing outside the VM claim, and they are therefore implemented
inside the bytecode core itself rather than reached through the runtime.
That is not a division of labour — it is what puts them inside the
`weavevm` differential corpus (§12.3), which runs the core in a raw boot
sector with no OS under it and so can call nothing that draws, sounds or
files. `alert`, `timer`, `saveState`, `loadState`, `playSound` and `tone`
go out to the runtime and are covered by `weavesession` instead.

#### 8.1.1 `rand` is a pinned LCG, seeded by `OSAPI_RAND`

`rand()` is `seed = (seed × 25173 + 13849) mod 65536`, then the answer is
`seed mod n` on the UNSIGNED seed. The state is `HS_SEED` (§4.7.2).

The generator is pinned rather than delegated because the model and the
machine have to agree op for op: `OSAPI_RAND` is the kernel's sequence and
`weavesim` cannot reproduce it, so a corpus case containing `rand` would be
untestable and — worse — would look like a VM defect the first time it
disagreed. What the platform's randomness is for is the SEED: the machine
takes `HS_SEED` from one `OSAPI_RAND` at VM start, so two runs of a game
differ; `weavesim --run` pins it at `0x1234`, so a scripted session is
reproducible; and the `weavevm` corpus pins it at `0x1234` too, which is
what makes `rand` a differential row rather than an excluded one.

(25173/13849 is the ZX Spectrum-era 16-bit LCG this tree already uses for
its own throwaway sequences; the low bits of any 16-bit LCG are poor, and
`seed mod n` therefore takes the whole word. It is a game's dice, not a
cryptographic anything, and §8.5 is the section that says why nothing here
is.)

### 8.2 `alert` and `timer`

`alert(msg[, fn])` raises the shared 3-button engine's one-button form
(`os88ui_ask`, OK only; message ≤ 34 chars, `OS88UI_AMAX` — the alert window
is `apps/os88ui.inc`'s 288×92 shape) and **returns immediately**; when a callback is
named, its `onalert` event arrives after dismissal. `timer(ticks, fn)` is
**one-shot** at 18.2 Hz granularity (55 ms floor — the platform's tick;
the faster FSX tick of SPEC.md §53.2.1 exists only inside the fullscreen
bracket, which v1 does not use); the `ontimer` event fires once; re-arm from the
handler for repetition. On kern_small `WM_TIMER` answers CF=1 and
`timer()` returns without arming — the app that needs it declared
`WABF_TIMER` and was told at load (§10.2).

### 8.3 `saveState` / `loadState` — the only file surface

The app's entire file access. State = the 128 globals, serialized:
`'WSV',0x1A`, version word (1), then 128 tagged cells with string/array
payloads flattened (strings length-prefixed; arrays count-prefixed;
component handles saved as comp_id; a handle that no longer resolves loads
as null). Written whole to **`SYSTEM/APPDATA/<bundle stem>.SAV`**, on
the UI task, inside the ONWAKE slice where file slots are legal, staged
through the transient claim (§1.4). Returns false — never a crash — on
refusal (no room, no file, no `SYSTEM/APPDATA`, write-protected disk), and
the status row says why. There is **no other file surface**: no open, no
read, no write, no directory listing, no path (§9.7).

**Not beside the bundle.** SPEC.md §19.9 is the platform's rule: *an
application's own state goes in `SYSTEM/APPDATA/` rather than beside the
user's documents*, and a `.WAB` is a user's document — the family disk puts
them in its `WEAVE/` and `LOOM/` folders (§11.2) because that is where the
user keeps things. A `.SAV` dropped next to one would appear in the folder
listing the user browses for apps, and on the common arrangement — the
bundle on a data floppy, the system on the boot disk — it would be the one
write that lands on the disk more likely to be write-protected. The path is
reached with §19.9's own bank/`GOTO`/act/`GOTO`-back idiom, tolerating
absence.

The cost, named: **two bundles with the same 8.3 stem share one `.SAV`**,
wherever they came from. That is the flat-namespace consequence of §19.9
everywhere in this system, it is what the sentence in the status row will
be about when it surprises somebody, and the alternative (a per-volume or
per-directory qualifier) is a path vocabulary §9.7 does not have.

`weavesim` writes `<bundle stem>.SAV` beside the bundle it was handed,
because a host has no `SYSTEM/APPDATA` and `--run` is a single-shot
harness; the SERIALIZED BYTES are the contract the two share, and they are
what `weavevm` diffs (§12.3).

### 8.4 Sound

`tone(freq, ticks)` is the floor and always present (`OSAPI_SND_TONE`,
speaker; the one worker-legal voice — the canvas worker uses it natively;
channel 8 is reserved and never the app's). `playSound(name)` plays a
named clip via `SND_PLAY` **with the documented cost stated to the
author**: it runs with the scheduler locked and **freezes the desktop for
the length of the clip**; a mouse click aborts it. Refused (returns, no
sound) where the capability is absent. v1 ships no clip-carriage in the
bundle — `playSound` refuses politely until a clip section exists (§13.2),
and the packer warns on its use; it is specified now so the name is not
re-invented.

### 8.5 What does NOT exist — the privileged surface

No bytecode op and no builtin reaches: file I/O beyond §8.3, the network,
`OSAPI_*` slots, other windows or instances, the clipboard, the loader,
memory claims, or dynamic component creation. The tree is fixed at pack
time; `hidden`/`shown` and cards are the dynamic UI. A bundle is data; the
worst a hostile bundle can do is waste its own slices — and §4.11 bounds
even that.

---

## 9. The exclusions

Each exclusion names its platform fact and where the fact is pinned. These
are **enforced at pack time** (§10.5) wherever a source file could express
them — discovered at pack, never at run.

### 9.1 No hover

No `:hover`, no mouseover/mouseout, no tooltips, no hover cursors. **No
passive mouse-move event exists**: `W_ONDRAG` fires only between the press
and the release of one gesture, and polling `OSAPI_MOUSE` alongside
tracking is forbidden (SPEC.md §13.7). The markup has no hover vocabulary
at all, so the gap is closed at the spec, not met in the field.

### 9.2 No CSS, and no colors on anything a reader reads

Style is §2.5.2's closed byte — bold, invert, align, cell w/h. Grey rounds
to black on 1bpp, two of three adapters are 1bpp, and half-honoured
fg/bg pairs produced invisible text twice in this tree
(docs/plans/completed/BROWSER-PLAN.md §2.2.1). State never rides on color (SPEC.md §39.4).

#### 9.2.1 The amendment: a `<canvas>` takes a palette

**This exclusion said "no colors" flat, and it is now "no colors on the flow
components".** A `<canvas>` and its `<sprite>`s take `paper`, `ink` and
`color` (§3.3, §6.10.7) out of the sixteen the adapter has. The amendment is
here rather than in §6.10 because an exclusion that quietly stops applying is
worse than one that never existed, and because what changed is not the
platform fact — it is which side of the fact the canvas was on.

**The fact has not moved: on a 1bpp adapter `OSAPI_GFX_BLIT1_PEN` is NOT
READ** (SPEC.md §5.4.2.2). That is the sentence §6.10.2 was written around —
using the pen to fix a polarity puts PONG up inverted on CGA — and read the
other way round it is exactly the property a palette wants: the composer already stores its buffer the framebuffer's way up, so a
pen is a **pure addition on VGA and a no-op on the other two**. Not a
reduction, not a dither, not a rounding: the identical band, in the identical
call, and CGA and Hercules produce the picture they produced before this
section existed, pixel for pixel.

**That is asserted in two halves rather than assumed.** The COMPOSER's half
is `weavecanvas` (§12.1.3): an uncoloured canvas emits the same spans in the
same count, and the six colour cases compose buffers byte-identical to the
same cases without a palette — the pen is a mapping on the way to the glass
and not a change to what was composed. The LOAD PATH's half is that a 1bpp
machine never sees a palette at all: `w_cvid.bpp` is 1 there, the three props
are not read, and `weavegame`'s 0.5–4.0 calls-a-frame assertion — PONG's own
counters, on a CGA MartyPC — is unmoved by the palette.

**Three things keep the original reasoning intact, and each is a rule rather
than an intention:**

- **Nothing a reader reads is coloured.** Every character WEAVE puts on a
  screen — labels, buttons, list rows, grid cells, the formula bar, alerts,
  menus — goes through the same painter with the same `CBLACK` on `CWHITE`
  it used before. The invisible-text defect BROWSER-PLAN §2.2.1 names needs
  text and a background pair, and there is still no way to spell one.
- **State never rides on colour** (SPEC.md §39.4) — and here it *cannot*,
  because the canvas is the one component with no state a reader is meant to
  recover: a sprite's position, its collisions and its score are events and
  properties the app renders into ordinary components. PONG's score is a
  `<label>`, and it is a `<label>` on VGA too.
- **A colour is art, and art already has a pack step.** `color` is a
  pack-time attribute and is deliberately NOT on §6.10's script surface
  (§13.2 prices making it one), so a running bundle cannot invent a pair the
  packer never saw — which is what keeps §5.4.2.2's fourth refusal a
  pack-time sentence (§10.5) rather than a frame that silently does not
  arrive.

### 9.3 No per-frame JS

No requestAnimationFrame, no frame callbacks beyond §4.11.1's bounded
`ontick`. At 10–30k ops/s a frame budget is ~500–1,600 ops while ONE
native 78-cell text row already costs 71 ms; game loops are native worker
code and JS receives discrete events only.

### 9.4 No text parsing in the runtime

WEAVE interprets bytecode and display lists only. Parsing lives in
`weavesim` (host) and `LOOM.OVL` (on-machine), because nothing on the
machine compiles C (SPEC.md §73) and the pack step is the only compiler
surface.

**One carve-out, and it is FX in the formula bar** (§6.9.2). A spreadsheet
whose cells cannot be typed into is not one, and a cell's source is text: it
is compiled where it is typed, by a resident recursive-descent compiler over
the whole of §5.1's grammar, emitting §5.3's RPN. The exclusion still holds
where it matters — **no WML and no WJS is ever parsed on the machine by
WEAVE**, so the display list and the bytecode still arrive compiled and the
pack step is still the only surface that compiles a program. What is
carved out is one small expression language (§5.1's grammar, §5.4's eight
functions), entered one line at a time by a person who is looking at the
result. The line this draws is the same one §5's own split draws: WJS is the
app's, FX is the user's.

### 9.5 No floats, longs, closures, objects, `this`, `new`, try/catch, regex, eval

16-bit int is WJS's number type — the toolchain has no long/float
(SPEC.md §73.7) and the VM inherits that honestly. Formulas get 32-bit
16.16 fixed point in the assembly FX VM instead (§5.2). There are no
bitwise operators in WJS v1 either — pinned so the grammar stays closed.

### 9.6 No transparency in any gfx call

`GFX_BLIT1`/`GFX_BLIT4` are opaque and no masked blit exists; sprite
transparency is resolved by AND/OR masks during RAM composition, built at
pack time (§2.11); XOR is the only reversible on-screen mark.

### 9.7 No arbitrary file I/O and no network

`saveState`/`loadState` against the `.SAV` file on the UI task is the
entire file surface (§8.3); a worker may not touch a file (SPEC.md §20.6
rule 7) and the network is a driver (SPEC.md §72) the runtime does not
bind in v1.

### 9.8 No timers under 55 ms in a window

The tick is 18.2 Hz; `WM_TIMER` is one-shot at that granularity and
refused entirely on kern_small. Faster ticks exist only inside the FSX
fullscreen bracket (SPEC.md §53), which v1 does not use.

### 9.9 No dynamic component creation

The tree is fixed at pack time; `hidden`/`shown` and cards cover dynamic
UI. This is what keeps layout §7's single flow walk instead of an engine.

### 9.10 No compressed bundles and nothing over 62KB

The directory-entry size must stand for the resident requirement so the
refusal happens before any disk I/O (SPEC.md §61.4's Frotz rule), and
every internal offset is a 16-bit word (§2.1).

### 9.11 No silent SND_PLAY

`SND_PLAY` runs with the scheduler locked, freezes the desktop for the
clip, and a click aborts it — stated wherever `playSound` is documented
(§8.4). `TONE` is the floor and the only worker-legal voice.

### 9.12 No 128KB machines

kern_small refuses `GFX_BLIT1`/`WM_TIMER`/`WM_ONDRAG` and its ~22KB heap
cannot hold a bundle + VM. WEAVE refuses at launch with the arithmetic
(§10.1). The family's floor is 256KB, one app at a time (§1.4).

### 9.13 No tabs, no multi-window apps, no popups

One window per instance; cards for screens. No tabbed panes, popup menus
or context-menu API exists in the WM (SPEC.md §12.2 gives menus; nothing
gives popups) and the family does not invent them.

---

## 10. Refusals

Refusal is a normal, visible path (SPEC.md §47: grey a fact, never a
guess; refuse with the arithmetic, never silently). The sentences are
pinned so three implementations refuse identically.

### 10.1 Memory — before any I/O

Ask = `ceil(filesize/1024) + vmKB + gridKB + canvasKB + wsmKB` from the
directory entry and the header (§2.2), where `wsmKB` is
`ceil(WSM_SIZE/1024)` when — and only when — `WABF_CANVAS` is set and 0
otherwise (§1.2.2: a bundle with no canvas never asks for the module). Refuse
when `OSAPI_MEM_AVAIL`'s total is short OR its largest free run cannot hold
the largest single claim:

> `This app needs <N>KB; the largest free run is <M>KB.`

on the glass, C64-SPEC §1.4 style: the window comes up, the sentence is in
the content area, the status row keeps it, and the toast fires too —
never a bare failed launch.

### 10.2 Capability — kern_small and absent slots

Tested by the slot's CF answer, per flag bit (§2.2.1), at load:

> `This app draws on a canvas (GFX_BLIT1); this kernel does not carry it.`
> `This app uses timers (WM_TIMER); this kernel does not carry them.`

`WABF_CANVAS` refuses the load; `WABF_TIMER` loads with the sentence in
the status row once, `timer()` inert and the input caret static (§6.7,
§8.2).

### 10.3 Missing or unreadable bundle — or a missing module

The C64-SPEC §1.4 shape, copied: window up, content area names the file
(`FORM.WAB missing`), permanent status-row line, toast as well. A
double-click that reaches a deleted file and an empty Deck directory both
land here.

**So does a module that cannot be fetched**, and it names the module rather
than the bundle: `WEAVE could not load its overlay; no bundle can open.`
(§1.2.1), and — for a bundle that declares a `<canvas>` and only then —
`WEAVE could not load its canvas core.` (§1.2.2). Both are parts of
`WEAVE.O88` (§1.2.5), so the cause is never a missing file: it is memory,
the read, or the program's floppy taken out of the drive it was launched
from, and `op_fetch`'s toast has already said which.

**LOOM's preview module refuses the same way** (§1.2.4), and the sentence is
LOOM's rather than the pane's: `LOOM could not load its preview module.`
The pane does **not** come up when it fires — there would be nothing
in it to look at — so the sentence goes to the status row and the editor
stays. It is checked when Preview is opened and never inside the paint, which
is §1.2.4's own rule and why a `W_PAINT` can far-call the module without
having to be able to refuse.

### 10.4 Malformed bundle

Bad magic, version ≠ 1, size word ≠ directory size, section count under
5 (§2.2), section out of bounds, unknown section type, unknown ctype,
reserved bits set, atom id out of range, **a required property absent**,
**a property outside §3.3's range**:

> `<NAME>.WAB is not a Weave bundle (<field>).`

with the field named. The runtime never guesses past a bad header — every
byte off a disk is hostile (SPEC.md §19).

The last two are the ones a reader is likeliest to skip, because the packer
already refuses them at pack (§10.5, §11.3) — and a `.WAB` on a disk need
never have been through a packer. **A required property absent is
malformed, never defaulted**: §3.3 requires `group` on a `radio`,
`cols`/`rows` on a `grid`, `w`/`h` on a `box`, `w` on a `spacer` and
`w`/`h` on a `canvas`, and §7.3 reads `box`'s, `spacer`'s and `canvas`'s
straight out of the record as their natural size — so a bundle missing one
lays the card out around a number nobody wrote. The field is
`required property`. **A property outside its range is malformed too**:
§3.3 bounds a `meter`'s `max` at 1–32000, an `input`'s `cols` at 2–60, a
`list`'s `rows` at 1–40, a `grid`'s `cols` at 1–26 and `rows` at 1–256
with cols×rows ≤ 6,140 (§5.6), a `canvas`'s `w` at 64–320 and a multiple
of 8 and its `h` at 32–160, a `canvas`'s `walls` at 0–15 and its `tick` at
0–255, and a `<sprite>`'s `x` at −320..320 and `y` at −160..160. The field
is `property range`. Both are
checked as the PROPS blocks are read (§2.6), before any of them reaches
the walk.

### 10.5 Pack-time refusals — the sentences name the platform fact

Format: `<file>:<line>: <message>`. The binding examples (weavesim and
LOOM.OVL print the same text; the corpus in `tests/weave/packerr/` holds
one case per rule, §12):

| trigger | message |
|---|---|
| unknown element | `<zap>: not a Weave element; the inventory is closed` |
| unknown attribute | `button: no such attribute "pad"; style is bold/invert/align only - two of three adapters are 1bpp` |
| hover vocabulary | `onhover: no hover exists; pointer movement reaches a package only between press and release` |
| color vocabulary | `color: no color here; a palette is a canvas's - grey rounds to black on 1bpp` |
| palette name | `canvas: paper="beige" is not one of the sixteen colours` |
| pen pair | `canvas: paper="blue" against ink="red": the two share no plane either way and GFX_BLIT1 refuses the pair` |
| oversize bundle | `bundle is 68112 bytes; the cap is 63488 - the directory size must stand for the resident ask` |
| ontick over budget | `ontick handler is 91 ops; the cap is 64 - per-frame JS does not fit 10-30k ops/s` |
| too many atoms | `188 app atoms; the cap is 187 - atom ids are one byte` |
| grid too big | `grid is 26x256 = 6656 cells; the cap is 6140 - the cell store plus its pool must fit a 26KB claim` |
| inline script | `script: inline script is not packed; name a .WJS file - the runtime never parses text` |

Unknown events, bad arity, undeclared identifiers, frame/stack overdepth
and every §3/§4/§5 limit refuse in the same voice: what was written, the
bound, the fact.

**A sentence carries no section number.** The reader of a refusal is the
author of the app, on a machine with no copy of this document, so a
`(WEAVE-SPEC 3.2)` or `(SPEC.md 13.7)` at the end of the line is noise to
them - and on LOOM's sidebar it was the part cut off at the window's edge.
The fact the citation pointed at is already in the sentence; the section is
in the packer's source beside the check. The same holds for every other
string either program shows (LOOM's empty screen once ended
`(WEAVE-SPEC 1.5, 11.2)`).

**The colour row says where colour LIVES** rather than denying it exists:
a `<canvas>` takes one (§9.2.1), and a refusal that denies a feature the
reader has just seen in `PONG.WML` is a refusal they cannot look up.
`tests/weave/packerr/color-vocabulary/` is the case. **The unknown-attribute
row illustrates itself with `pad`** and not with `color`, which no input can
reach — the colour vocabulary is tested one branch earlier and answers the
row above it. An example that cannot be produced is what a second
implementation writes its code from.

**An FX formula refuses in §6.9.2's words, not in a second set of its own.**
LOOM's FX pre-compiler **is** `apps/weave/wfxc.c`, `#include`d rather than
rewritten (§1.2), so the family says the same thing whether the formula was
typed into a cell or packed out of a `.WFX`, and `tools/weavesim.py` uses
the resident compiler's sentences. The pack-time line is
`<file>:<line>: formula: ` followed by §6.9.2's sentence. Those sentences
are shorter and do not quote the offending name — `formula: SUM MIN MAX AVG
COUNT IF ABS ROUND is the whole set.` rather than naming the function that
was written — because the resident compiler's string literals are RESIDENT
bytes (SPEC.md §73.14 — only code moves into an overlay) against a ceiling
the runtime is a few hundred bytes under (§1.2).

The `.WFX` LINE FORMAT keeps its own wording: a cell's left-hand side and a
plain numeric cell are §11.2's line grammar, not §5.1's formula grammar, so
`"C9 is outside the 3x4 grid"` and `"1.23456: at most 4 fraction digits;
16.16 resolves to 1/65536"` are the sheet file's sentences.

### 10.6 Script errors — at run time

A script error stops the current handler (stacks cleared, ring kept),
puts the sentence where the runtime has one to put (§10.6.0), and the app
lives on:

> `Script error in <fn>: divide by zero.`
> `Script error in <fn>: out of string space.`
> `Script error in <fn>: array index 12 of 10.`
> `Script error in <fn>: too deep.`
> `Script error in <fn>: grid pool full.`

The CODE section carries no name table (§2.8), so `<fn>` is the function
INDEX (`fn 3`) — unless the bundle carries SOURCE, in which case the
overlay's diagnostics resolve the index to its name. Pinned so nobody
invents a name table the format does not have.

#### 10.6.0 There is no status row while a card is up

"The status row" is §10.1's — the bottom row of the content area — and it is
available exactly when a card is NOT painted over it. §7.1.1 gives the family
no status strip of its own and §6.12 gives the card the whole content box, so
a script error raised while an app is running has nowhere to put a line that
is not on top of the app's own last row.

It therefore goes to the **toast** (SPEC.md §59 — the platform's transient
row, which costs this window no pixels and takes itself down) and is KEPT in
the runtime's status string, where the overlay's Bundle Info shows it to a
user who missed it. §8.3's refusals take the same route. The Deck and
§10.1–§10.4's refusal screens still use the status row, because on those
there is nothing else in the box.

#### 10.6.1 The complete list

The whole set, and the set the `weavevm` corpus (§12.3) diffs; the
commonest by a distance is `type mismatch.`:

| sentence | raised by |
|---|---|
| `type mismatch.` | arithmetic on a non-int pair (§4.4), `NEG`, an ordered comparison that is not int-int or str-str, `GETP`/`SETP`/`CALLM` whose receiver is not a component, `INCG`/`DECG` on a non-int global, `AGET`/`ASET` on the wrong types, `str`/`len`/`substr`/`find`/`tone`/`alert`/`timer` on the wrong argument type, a string written to a numeric property or a number to `text`/`label` |
| `divide by zero.` | `DIV` or `MOD` with a zero divisor |
| `out of string space.` | a concatenation over 255 bytes; an arena allocation that does not fit after a collection; the 65th list-item override (§4.8.1) |
| `too deep.` | the eval stack reaching 64 cells, or `CALL` at 16 frames |
| `array index %d of %d.` | `AGET`/`ASET` out of range |
| `bad opcode.` | §4.5.1's bounds, every one of them |
| `bad builtin.` | a `BUILT` index of 12 or more |
| `no component %d.` | a comp_id no card in this bundle declares |
| `no property "%s" on a %s.` | an atom outside §6's get/set surface for that ctype |
| `no method "%s" on a %s.` | ditto, for `CALLM` |
| `no method.` | a method atom legal for the ctype that the runtime does not implement |
| `list index %d of %d.` | `list.get`/`list.set`/`.sel =` out of range |
| `grid cell %d,%d of %dx%d.` | a grid method's 1-based row/col out of range |
| `cell is #DIV0.` | `grid.cell()` on a cell holding the FX error value (§5.2) |
| `cell %s is out of int range.` | a 16.16 cell whose integer part is not a signed 16-bit int |
| `frame %d of %d.` | `sprite.frame =` past the sprite's frame count |
| `card %s of %d.` | `app.go()` outside 1..card count |
| `start(%s): fps is 1..18.` | `canvas.start()` |
| `rand of %s.` | `rand(n)` with n < 1 or a non-int |
| `grid pool full.` | the cell store cannot take another cell (§5.6) |

`%d` is decimal with a leading `-` where negative; `%s` renders an int the
way `str()` does. The sentence always ends in a full stop, and the whole
line always begins `Script error in fn <N>: `, where N is the index of the
function the error was raised INSIDE — the innermost frame, not the
handler the event named.

### 10.7 The runaway alert

§4.11's `Script is still running. Stop it?` — Yes / No. The one modal the
runtime ever raises on its own.

---

## 11. The pack step

### 11.1 Two packers, one output

`weavesim --pack PROJECT/ -o MYAPP.WAB` (or `--pack MAIN.WML`) on the host;
`File → Pack Bundle  ^P` in Loom, whose LOOM.OVL carries the compilers and
the bundle writer. **The gate is byte identity**: Loom's pack of every demo and
template must equal `weavesim --pack`'s output byte for byte (§12.4) —
two implementations written from this file, sharing no code, which is
what makes an on-machine compiler trustworthy at all. §2.14's determinism
rules exist for this gate.

### 11.2 A project

A folder: `MAIN.WML` (required), `MAIN.WJS` (iff a `<script>` names it),
`SPRITES.WSP` (iff sprites, §3.6), `SHEET.WFX` (iff a grid has initial
cells: lines `<cellref> = <formula|number|"label">`, one per cell, packed
in file order into CELLS row-major). All 8.3 names, plain files any
editor could touch.

**The `.WFX` takes blank lines and `#` comments**, and both packers do — the
committed `apps/weave/demos/sheet.wfx` relies on it. **The `.WSP` takes
neither** (§3.6 says why), which is the asymmetry to know about before
writing one.

**The companions are found by the `.WML`'s own stem first, then by the
spellings above**: a project whose entry file is `FORM.WML` may carry
`FORM.WJS` / `FORM.WFX` / `FORM.WSP`, and `MAIN.WJS` / `SHEET.WFX` /
`SPRITES.WSP` are what a folder named by §11.2 uses. The `<script src="">`
attribute names the script outright and is authoritative for that one file.
Both packers must agree about WHICH FILE they read or §11.1's byte-identity
gate is comparing two different projects.

**A FLAT FOLDER holding several projects is legal and slightly confusing**,
and the family disks are built that way: the fallback spellings are
per-DIRECTORY, so `FORM.WML` beside `SHEET.WFX` lists that sheet as its own.
Nothing is miscompiled — a project with no `<grid>` never reads a `.WFX` at
all, and both packers do the same thing for the same reason — but the file
switcher shows a file the project does not use.

**A folder per project is what §11.2 describes, and since §1.2.5 a
distribution disk can hold one.** Until then the fence was SPEC.md §73.14's
and it cut both ways: a double-click on a source left the launched instance
standing in the DOCUMENT's directory (SPEC.md §54.9, §19.2.1) and `LOOM.OVL`
was resolved in *that* directory, so LOOM opened from `PROJECTS/FORM/` had not
got the half of itself that compiles; `File → Open Project…` was no different;
and a bundle Pack wrote beside its sources needed WEAVE's own two modules in
that directory too. So the family disks shipped two WHOLE folders, `LOOM/`
carrying a second copy of the runtime (~42KB a disk), and wave 7 photographed
the per-project layout refusing by both routes.

Both packages now carry their modules as PARTS fetched from the folder each
was launched from (§1.2.5), so nothing is resolved in a document's folder any
more, and the family disks are two folders that each hold ONE program:

| folder | carries | because |
|---|---|---|
| `WEAVE/` | `WEAVE.O88`, `FORM.WAB`, `SHEET.WAB`, `PONG.WAB`, and `BUNDLES=` | the compiled programs beside the runtime - tidiness, no longer a fence |
| `LOOM/` | `LOOM.O88` and the demo sources | the IDE beside what it edits; Pack writes its bundle BESIDE the sources (§11.4), and a double-click on `LOOM/<X>.WAB` opens `WEAVE.O88` out of `WEAVE/` - the volume's `ASSOC.DAT` names the folder (SPEC.md §54.7.1) |
| root | `CATALOG.TXT`, `SYSTEM/APPDATA/` | the note that says the above in the reader's words; the state folder nothing is launched from (SPEC.md §19.9) |

The 360KB Weave disk is 116 of 354 clusters with the family whole (`make
loomdisk`'s, the same two folders without `CATALOG.TXT`, 113), where it was
160 with the second runtime (§1.2.5 has the table). `LOOM/` ships with 32
directory slots (`--dir-slots`) because the kernel does not grow a directory
(SPEC.md §18.5) and Pack SAVES into that folder. `weavesmoke` opens `WEAVE/`
before the bundle and `weaveprev` opens `LOOM/` before the source, so both
routes are driven on every soak run.

**A folder per project is the right shape for a project a person KEEPS** —
sources edited from a LOOM launched anywhere, on any disk the association
can find LOOM from - and it is what `weavesim --pack PROJECT/` takes on the
host, where no module has to be found.

### 11.3 What the packer validates

Everything §3, §4, §5 and §10.5 state, plus: every event names a defined
function; every `id` referenced from script exists; radio groups have ≥ 2
members; the entry card exists; section arithmetic (§2.2–§2.3) checks
before write; the finished bundle re-reads through the packer's own
independent reader before it is written to disk (a self-check, not the
t_wab gate — that one stays independent). Errors list with line numbers;
Loom shows them in the sidebar and jumps the caret to the first
(pack-on-save is Loom's default; caret-to-error is the loop's whole
speed).

### 11.4 On-machine specifics

Pack stages the image in a transient claim, writes the `.WAB` whole on the
UI task, and refuses politely (toast + sidebar) when the overlay cannot load
or the claim cannot be had — Pack is a menu command and menu commands may
refuse (SPEC.md §73.14).

**It takes TWO transient claims, not one, and both are freed when Pack
ends:** a 62KB OUTPUT claim (`LM_OUTKB`, 63,488 = §2.1's cap exactly), and a
50KB SCRATCH claim (`LM_WORKKB`) holding every compiler table. The second
exists for SPEC.md §73.14's reason: the compilers are overlay tenants, so
their CODE ships in `LOOM.OVL` and costs the resident image nothing, while
*"every global, literal and bss byte it names stays resident and
DS-relative"*. A 5,000-byte component table declared as a C array would be
5,000 bytes of `LOOM.O88`'s resident image for a body that runs once per
Pack. So the tables are byte offsets into a claim and the resident cost of
the whole pack step is one segment word. `apps/loom/loom.h` lays the regions
out and each carries the sentence that refuses past it.

**112KB of transient claim is a number, and it is stated rather than
discovered.** §10.1's arithmetic runs before any of it is taken, and a
machine that cannot spare it refuses with both figures in the same voice a
bundle's refusal uses. The family's floor machine for LOOM is therefore the
640KB XT that `vm/xt-weave` is, and the 256KB XT of §1.4 runs bundles rather
than building them. The scratch's regions are sized from stated bounds, not
from the format's maxima, so a feature that needs the room can take it back
region by region with a refusal sentence apiece.

**The bounds, and each has a sentence.** 6,144 bytes a source file and 400
lines; 6,144 bytes of interned string; 1,280 WJS tokens; 6,144 bytes of
compiled bytecode; 1,024 property records; 384 starting cells; 255 formulas;
4,096 bytes of compiled formula; 6,144 bytes of sprite art. Every one is at
least four times the largest thing the three demo projects and the four
templates contain, and every one refuses in §10.5's voice — what was written,
the bound, the fact — naming §11.4 as the fact.

---

## 12. The testing contract

### 12.1 weavesim — executable spec, oracle, table generator

`tools/weavesim.py` is three instruments (the htmsim precedent):

1. **The executable spec**: parses, compiles, packs, lays out, runs WVM
   and FX, and renders (`--render`) the cell-grid layout per adapter.
2. **The oracle**: every differential gate diffs the 8086 against it —
   end states, transcripts, layouts, recalc results.
3. **The generator**: `--emit-optab` (the WVM jump table), 
   `--emit-foldtab` (the Latin-1 fold, from htmsim's one definition) and
   `--emit-foldtab-c` (the same 128 bytes as a C initialiser, because
   LOOM's scanners are C in an overlay and a C file cannot name an nasm
   table), `--costs` (§14's table), `--emit-vmcorpus` (§12.1.1) — shared
   tables the model and the 8086 cannot drift apart on.

#### 12.1.1 `--emit-vmcorpus` — the differential corpus, generated

`python3 tools/weavesim.py --emit-vmcorpus <dir> -o <out.inc>` compiles
every `.wjs` in `<dir>` (sorted by file name — the harness has to visit the
cases in the model's order or a comparison is not one), runs each on the
model's own WVM, serializes the end state by §8.3's rules, and writes ONE
nasm `%include` carrying, per case: the CODE section bytes exactly as a
`.WAB` would carry them, the ATOMS section, the entry function index, and
the expected end state — plus, for a case that ends in a script error, the
expected §10.6 sentence.

It is a **generator and not a test**: the file it writes is assembled into
`apps/weave/hosttest/weavevm.asm` beside the SHIPPING `wvm.inc`, and the
comparison happens on an 8086 in raw QEMU (§12.3). The corpus lives in
`tests/weave/vmcorpus/`, one `.wjs` per subject, and each file's first
comment line is the case name the harness prints.

Two rules, both learned elsewhere in this tree and both load-bearing here:
**the model must visit the cases in the harness's order** (`tools/c64dec.py`
says so about a checksum and it is just as true of a listing), and the
corpus carries **negative controls** — cases whose expected state is
deliberately wrong, which the harness must FAIL. A differential that cannot
see a broken core has proved nothing.

#### 12.1.2 `--emit-fxcorpus` — the FX VM's half of the same gate

`apps/weave/wfx.inc` is a second interpreter and it gets the same treatment,
in the same boot sector, generated by
`python3 tools/weavesim.py --emit-fxcorpus <dir> -o <out.inc>`. The corpus
lives in `tests/weave/fxcorpus/`, one `.fx` file per subject, each carrying a
`grid <cols> <rows>` line, `<cellref> = <number|"label"|=formula>` lines in
`.WFX`'s own syntax (§11.2), and then `? <formula>` lines — the expressions to
evaluate. The generator compiles each with the model's `FxCompiler`, evaluates
it against the model's own cell store, and writes per case: the cell store as
§5.6 bytes, the compiled RPN, and the expected 16.16 result or `#DIV0`.

**It is generated from a cell store and not from a table of answers**, which
is the point: the machine's FX VM reads the same §5.6 image the runtime's does
— dense array, pool slots, kinds 1 through 6 — so a defect in how a cell is
READ shows here rather than in the app. The negative controls are the same
rule as §12.1.1's: cases whose expected answer is deliberately wrong, which
the harness must FAIL.

The FX rows are the first gate on any change to the FX VM, before the grid
is looked at: an interpreter diffed after its component is built reports
its defects as widget defects.

#### 12.1.3 `--emit-cvcorpus` — the canvas core's, and the ONE it had to invent

`apps/weave/wspr.inc` and `apps/weave/wwork.inc` are a third core and they get
the same treatment, in a boot sector of their own
(`apps/weave/hosttest/weavecv.asm`, driven by `weavecv.sh`), generated by
`python3 tools/weavesim.py --emit-cvcorpus`.

**It is the only differential in this family whose oracle had to be
invented.** `weavevm` diffs two interpreters' end states; `weavegrid` diffs
the band composer against the model's own `band()`; `weavegfx` diffs a card
against `--render`. §6.10.2's composition has none of that, because the
model deliberately does not draw pixels and the canvas's buffer is not on
any card: a sprite composed one byte to the left, or a dirty run one band
too short, is invisible in every screenshot this family takes and reaches a
person as "the game flickers a bit". So the model carries a composer —
`CvCanvas`, written from §6.10.1 and §6.10.2 and from nothing else — and
this row is the machine's half of it.

Per case the harness builds a canvas claim, places its sprites, runs N frames
and compares four things: **the sprite records** (the 1/16-px accumulators,
the pixel positions, the velocities after every bounce, the score latch, the
frame nibbles), **the staging ring** record for record, **the SPANS** the last
frame emitted — five words each, `(first band, band count, first byte column,
column count, pen)`, one per `GFX_BLIT1` the module would have called, which
is the number §14 prices — and **the composed buffer, byte for byte**. Plus DF,
which every routine in both files promises to leave clear.

The span record is five words and not two because a span that is right
about its rows and wrong about its columns draws the same picture in the
wrong colours. The six colour cases (`col-one`, `col-two`, `col-share`,
`col-paper`, `col-hidden`, `col-empty`) assert the palette's central claim
by `cmpbuf` as much as by `cmpblits`: **their composed buffers are
byte-identical to the same cases without a palette**, because a pen is a
mapping applied on the way to the glass and not a change to what was
composed. The palette rides in an OPTIONAL eleventh field of the case row,
so an uncoloured case's expectation is the same bytes with or without it.

Two divergences from §12.1.1's and §12.1.2's shape, both deliberate:

- **The corpus is a TABLE in `weavesim` and not a directory of files.** A WVM
  case is one `.wjs` and an FX case is one `.fx`; a canvas case is a canvas, a
  set of sprite images, an initial placement *and* a frame count — four kinds
  of thing — and a text format for it would be a fifth language in a family
  that already has four. The art is real `.WSP` text parsed by `parse_wsp`, so
  the one part that has a language keeps it.
- **The harness builds the claim itself rather than calling `WSMV_BIND`**, and
  that is §12.2's independence rule applied to a layout instead of to a file:
  it shares with the module only `apps/weave/wsmabi.inc`'s constants, so a
  §6.10.4 the two read differently is a failure rather than an agreement. The
  dispatcher's own verbs are exercised on the machine, by `weavegame`.

The negative controls are §12.1.1's: one case whose expected BUFFER is
deliberately wrong (`NEG-buffer`), one whose expected STATE is
(`NEG-state`), and one whose expected SPAN COLUMN is (`NEG-span`), all of
which must FAIL, and `weavecv.sh` refuses a run in which none fired.

`--selfcheck` runs its unit corpus and the pack/read round-trip;
`build/.weave-hostchecks` stamps it as a prerequisite of the three demo
bundles `all` packs, so a broken model stops the pack rather than writing
bundles from it (the RunCPM stamp pattern).

### 12.2 t_wab — the independence rule

`tests/unit/t_wab.py` reads the demo `.WAB`s that `all` packs host-side
and asserts header arithmetic, section alignment and bounds, atom-pool
integrity, UISTREAM record validity, CODE jump-target bounds. It is
written from THIS document and **shares no code with any packer** — the
`tools/wordfmt.py` pattern: two implementations agreeing by accident of
shared code is the failure the rule exists to prevent. It registers as a
soak row (host-side, no build): the `.WAB` format is this family's, and
`fast` does not carry one package's business for every other contributor
(docs/WRITING-TESTS.md 2.1).

### 12.3 The suite rows

Respecting the enforced tier budgets (fast 30 s host-only; full 180 s;
soak unbudgeted). `needs`, `secs` and `wants=` are `tests/suite.py`'s:

| tier | row | what |
|---|---|---|
| soak | `wab` | §12.2 — `tests/unit/t_wab.py`. Host-side and a tenth of a second, but per-package, so `soak` (docs/WRITING-TESTS.md 2.1) |
| soak | `lmpack` | LOOM's compilers built with the host's `cc` and diffed against `weavesim --pack` (§12.3.3) — the dev loop, not the gate |
| soak | `weavesmoke` | MartyPC boots, opens `WEAVE/FORM.WAB`, asserts drawn-window STRUCTURE (never a golden screenshot) on both 1bpp GLaBIOS twins; needs marty and the C toolchain, builds its disk in a private tree (`tools/os88build.py`) — the family's widest single row. It was the family's ONE full-tier row until docs/WRITING-TESTS.md 2.2: `full` asks only whether the OS is obviously broken, and a package is not the OS |
| soak | `weavevm` | raw-QEMU SS≠DS boot-sector differential corpus vs weavesim (the rcz80test shape) — **both cores**: the WVM's end states (§12.1.1) and the FX VM's results and errors (§12.1.2) |
| soak | `weavecanvas` | raw-QEMU SS≠DS differential of the CANVAS core against the model's composer — sprite records, the staging ring, the emitted SPANS (§6.10.7) and the composed buffer (§12.1.3) |
| soak | `weavesession` | MartyPC scripted replay of a real session, diffed against `weavesim --run`'s end state (§12.3.1) |
| soak | `weavegfx` | pixels-vs-model with no goldens — transcript diffing is structurally blind to drawing defects (zgfx's whole reason) |
| soak | `weavegrid` | recalc vs weavesim + incremental-equals-full-repaint (the tests/tpdraw.py identity gate) |
| soak | `weavegame` | wireflick with `PONG.WAB` as the load, reading `WEAVE.WSM`'s own frame and blit counters (§14) |
| soak | `weavelat` | uilat's cycle-exact bar with a Weave form as the load |
| soak | `weavepack` | Loom's pack byte-identical to `weavesim --pack`, in the OS — every demo and every template packed ON THE MACHINE, read back off the guest's floppy and compared whole; then `tests/weave/packerr/` through LOOM for §10.5's sentence identity. THE GATE for §11.1 |
| soak | `weavefuzz` | host-side: damaged projects through both packers, asserting they agree about whether the result is a program and about its bytes |
| soak | `weaveprev` | LOOM's Preview pane against `weavesim --render --preview` (§1.7.1) — `weavegfx`'s three assertions aimed at the pane, for all three demo projects on both 1bpp adapters. The module is a second compilation of the runtime's own painter, so a defect here is either the seam or the segment and never the picture |
| soak | `weaveone` | §1.4's 256KB machine: two bundles opened on a 256KB MartyPC, the second refused by the kernel's loader before any I/O (`[ld_status]` = `LD_ENOMEM`), no second window, the first app still running. `make xt-weave-256` is the same machine on 86Box and is manual evidence, because 86Box has no automation socket (docs/TESTING.md) |

Every `tests/weave*.py` is registered in `tests/suite.py`
(`tests/unit/t_registry.py` fails the build otherwise). `os88test.py soak
-k 'weave*'` is the family's command and belongs in the pre-release ritual.

#### 12.3.1 What `weavesession` actually reads, and why not a transcript

**Not a transcript build.** A build of the runtime that prints a
transcript on a serial port (the zharness shape) is a second implementation
of the thing under test — it could be right about a machine the shipping
build gets wrong — and a permanent tax, because every state a later change
adds has to learn to serialize itself. Frotz needs one because an
interpreter's whole output is text; WEAVE's output is a picture and a set of
component states.

So `weavesession` drives the SHIPPING package under MartyPC and reads
back only facts that are on the glass or in the kernel's own window table:

- a `<meter>`'s fill, in pixels, which is an exact reading of the `value`
  the VM wrote (`doGreet` sets `count.value = greets`);
- a `<check>`'s glyph, before and after a click, which is `checked`;
- whether an ALERT WINDOW exists — `alert()` raising and its callback
  arriving after dismissal are two separate, structural facts;
- that a row of the card CHANGED, where the change is a string the model
  predicts but the reading cannot spell (§12.3.2).

and diffs each against `weavesim --run` given the same event script. Every
one of those is a value the bytecode computed, arriving through the whole
stack — ring, slice, `SETP`, painter, primitive — with nothing in the path
that exists only for the test.

#### 12.3.2 Reading text off the glass is by CONSISTENCY, never by faith

Where a session's assertion is about a string, the row reads the cells with
`tests/rczex_ocr.py`'s harvesting reader (SPEC.md §74's own instrument) —
the 8×8 face comes from the machine's BIOS at boot (`kernel/font.inc`) and
is not in this tree, so there is no font to compare against and glyphs are
LEARNED from rows whose text is already known: the card's static labels,
which are painted from ATOMS before a line of bytecode has run, and the
menu bar's. A character the learning rows never contained reads back as
`?`, and the assertion is: **every learned glyph must match the model's
string, and no learned glyph may appear where the model says another
one does.** That catches `HELLO, x!` against `Hello, x.` on the `e`
alone, and it never fails for a font this tree cannot see.

Stated because the alternative — asserting the string outright — would
report a machine with an unusual BIOS font as a broken VM.

#### 12.3.3 `lmpack` is the dev loop; `weavepack` is the gate

`tests/unit/t_lmpack.py` builds LOOM's compiler sources — the SHIPPING
text, `#include`d by `apps/loom/hosttest/lmhost.c` and not a copy of it —
with the host's `cc`, stands the two claims up as plain arrays, packs every
demo and every template, and diffs each result against `weavesim --pack`
byte for byte; then it runs `tests/weave/packerr/` and compares the two
packers' sentences. It is a SOAK row: `soak -k 'lmpack'`, which is what a
change to either compiler runs. It was a fast row until
docs/WRITING-TESTS.md 2.1, and six seconds of every contributor's build for
two packages is what that rule is about — the dev loop it names below is
this family's dev loop, not the tree's.

**It is NOT the gate, and the difference is one word wide: `int` is 32 bits
there and 16 bits here.** So the compilers are written never to depend on
the width — every place §4.4's 16-bit wrap is the answer masks explicitly —
and this harness proves the LOGIC while `weavepack` proves the ARITHMETIC. A
green host run is exactly the evidence that would be mistaken for the gate.

The one routine the harness re-implements rather than shares is `wfx_frac`
— §5.1's decimal-to-16.16 conversion, ten instructions in
`apps/weave/wnum.inc` — because nasm is not in that build. A disagreement
about a fraction is looked for there first.

### 12.4 The gates that bind

- **The SPEC.md §7.3 latency bar**: 37–70 ms click-to-action, measured by
  tests/uilat.py's cycle counting — the JS slice design must not push a
  Weave form past it.
- **wireflick** (SPEC.md §78.9's instrument): frame rate and
  flicker with the game as load — the canvas's double-draw and pacing
  gate.
- **The tpdraw identity**: every incremental redraw pixel-identical to a
  forced full repaint — each rule it enforces was a shipped defect first.
- **The zgfx shape**: pixels against the model's bookkeeping, no goldens.
- **The pack identity**: §11.1, host vs machine, byte for byte.
- **The field-measurement rule**: no performance claim ships on emulator
  evidence alone (docs/FIELD-MACHINES.md binds whoever reads a result);
  §4.12's contract number is PENDING a field run (WEAVE-PLAN §4.2), and the
  About banner is how the machine reports its own.

The three emulator-invisible defects — visible redraw, double-draw flash,
input overrun — are exactly a widget library's failure modes, and every
drawing change gets looked at on a 1bpp adapter before it is called done
(SPEC.md §39.4).

---

## 13. What is built, and what is deferred

### 13.1 What is built

Everything this document specifies is built and shipped, with the
exceptions listed in §13.2. The family arrived in eight waves — the
contract and `weavesim`, the viewer, the VM, the `<grid>`, the `<canvas>`,
LOOM, Preview's picture with the distribution disk, and the canvas palette —
each gated before the next began; docs/plans/completed/WEAVE-PLAN.md §5 is
the record of them and of what each found. What binds today:

- **The size line.** `os88pkg.py` prints the resident count on every build
  and §1.2 carries the measured figures: WEAVE 60,902 and LOOM 61,194
  against SPEC.md §20.1's 61,440. Both packages are within a few hundred
  bytes of the ceiling, both overlay tenant lists (§1.2.1, §1.2) are spent,
  and the two second segments (§1.2.2, §1.2.4) exist because of it. A
  string literal is a resident byte even when the code naming it is in the
  overlay (SPEC.md §73.14), which is why sentences are spelled once and
  kept short (§10.5), and why SmallerC's per-site literal emission is worth
  knowing about: the validator's field names are spelled once each in
  `apps/weave/wval.c` for that reason.
- **The gates.** §12.3's rows, all registered; `python3 tools/os88test.py
  soak -k 'weave*'` is the family's command. The pack identity (§11.1) is
  green host-side (`lmpack`, `soak -k 'lmpack'`) and on the machine
  (`weavepack`); `tests/weavefuzz.py` found no project the two packers
  disagree about.
- **The machines.** `vm/xt-weave` (640KB XT, `build/weave360.img` in B:),
  `vm/386-weave` (386DX/25, `build/weave.img`), `vm/xt-weave-256` (§1.4's
  floor machine), `vm/286-525-weave` and `vm/286-525-loom` (the 1.2MB
  geometry). All are 86Box and manual evidence; no gate rests on them.
- **The distribution.** `make weavedisk` and `make loomdisk` in four
  geometries, laid out per §11.2; SPEC.md §19.10's `WEAVE/` and `LOOM/`
  folders on the everything disk and the live media; `BUNDLES=` adds a
  user's own, and the cluster-fit refusal is `tools/os88disk.py`'s
  (`packages need N clusters; disk holds M`).

### 13.2 Deferred, with the arithmetic attached

Recorded in docs/plans/completed/WEAVE-PLAN.md; listed here so the spec says what it is
NOT promising:

- **The Deck** (§1.6) — the launcher for a runtime started empty. What ships
  is a placeholder card naming the two routes into a bundle; the listing,
  the recents in `SYSTEM/APPDATA/` and the ICON rows are not built, and
  §2.12's icon is drawn by nothing until they are.
- **SOURCE round-trip in LOOM** (§2.13) — no with-source Pack option and no
  `File → Open` of a `.WAB`. `weavesim --pack --with-source` is the only
  writer of the section.
- **A kernel launch-by-name slot** — an owner conversation; the Reload loop
  (§1.7) dissolves the IDE's need at zero kernel cost, so this is an upgrade
  path, never a dependency.
- ~~**MOVABLE claims**~~ — BUILT (§1.2.6): every long-lived claim of both
  packages moves, and handle indirection (§4.8) and base-relative addressing
  were what kept it a proc of rewrites rather than a re-architecture.
- **Syntax highlighting in Loom** — zero precedent in the tree; the CHP
  substrate (SPEC.md §68.3) doubles document memory.
- **FSX fullscreen games** (SPEC.md §53) — the canvas is windowed,
  arkanoid-class.
- **v2 cut list**: multiline field, a second grid, clip carriage for
  `playSound` (§8.4), a scan-code word in the canvas `onkey` record
  (§6.10.5).
- **Preview's GESTURE** — the pane draws and does not arm (§1.7). Arming
  needs `apps/weave/wact.c`'s press/release pair and the field pool under it
  in `LOOM.WPV`, plus a click verb, plus a rule for what a fired handler
  means in a program with no VM.
- **A `<grid>` and a `<canvas>` body in Preview** — drawn as their frame
  (§1.7.1), because a grid's picture is the band composer over a cell store
  and a canvas's is the compositor inside `WEAVE.WSM` on a worker. The oracle
  draws the same frame, so this is a stated scope and not a divergence.
- **A card switcher in Preview** — `WPVV_PAINT` takes a card index (§1.2.4)
  precisely so that one is a UI question rather than an ABI one; LOOM always
  passes 0, the bundle's entry card.
- **A 4bpp canvas buffer and `GFX_BLIT4`** — rejected with arithmetic.
  PONG's buffer is `(240/8) × 120` = 3,600 bytes; at four bits a pixel it is
  **14,400**, past the 8KB §2.2's canvas byte can express and past §6.10.4's
  whole derivation, and the composition cost moves with it: the run's clear
  and every sprite's OR are four times the bytes, and the mask shifter
  becomes a nibble shifter with no shared carry. It buys **per-pixel** colour
  where §6.10.7's spans buy per-sprite colour, which is the only thing sprite
  art in this family has ever wanted, against 1.3% of a frame for the pen.
- **A scriptable `color`** — `sprite.color = 4` from WJS. Two lines in
  `wcanv.c` (the field id exists), and it costs the one property that makes
  §6.10.7 safe: a pair the packer never saw. SPEC.md §5.4.2.2's fourth
  refusal would then arrive mid-frame, as a band that does not appear, on a
  path §6.10.2 says has no second answer. A version that wants it needs
  either a run-time legality clamp (and a rule for what a clamped colour
  looks like) or a palette restricted to black and white paper.
- **Colour on the flow components** — `<label color="red">`. Cheaper than it
  looks and still wrong here: `OSAPI_FONT_RUN` already takes an ink/paper
  pair, so a coloured label is zero extra gfx calls and ~100–150 resident
  bytes. What stops it is SPEC.md §39.4: a glyph rounds to BLACK on 1bpp, so
  a coloured *ink* would degrade exactly, but a coloured *paper* goes through
  `gfx_ink`'s reduction and can come back a dither — so the vocabulary would
  have to be half of a pair, and a half-honoured fg/bg pair is the defect
  §9.2 exists to name. It also puts colour on the things a reader READS,
  which is the line §9.2.1 draws. `LOOM.WPV` compiles the same painter a
  second time, so the change is two images, not one.
- **Narrowing a dirty run to its dirty COLUMNS** — §6.10.7 measures PONG at
  2.040 calls a frame against 1.005, and every one of the extra 1.035 is a
  paddle re-blitted because a band is full width. Column-bounded runs would
  take it back to ~1 and cut the bytes as well, on both the coloured and the
  uncoloured path — which is why it is its own change: it moves §12.1.3's
  whole corpus and §14's two canvas rows.

---

## 14. Appendix: the component cost table

**Regenerated by `weavesim --costs`** — do not edit the numbers by hand;
the model owns them (calibrated against the measured constants: 756 µs
per gfx call, ~900 µs per glyph cell, ~71 ms per 78-cell row, band
composer 860 µs/call + 173 µs/cell, PERFORMANCE.md Set 68). Regenerate
after any change to §6 or to the model. Field figures land on the 5150
and supersede modelled ones row by row (§12.4).

**The band composer's two constants are Set 68's, confirmed for
`wband.inc` itself by PERFORMANCE.md Set 114**: 915 µs a call and 162 µs a
cell against 860 and 173, six per cent apart in opposite directions on a
harness whose quantum is one count of 0.359 ms; a 79-cell row measured
13.7 ms against the model's 14.5. Set 114 also settles §6.9.1's inversion:
inverting the header band and the selected cell costs **0.4%**, where a
second `gfx` call would have been ~756 µs.

| component | interaction | gfx calls | modelled cost |
|---|---|---|---|
| label | .text set (20 cells) | 1 | ~19 ms |
| text | repaint (per wrapped row, 40 cells) | 1/row | ~37 ms/row |
| rule / box / spacer | card paint | 1 / 1 / 0 | ~0.8 ms |
| meter | .value delta | 1 | ~0.8-1 ms |
| button | press+release | ~2 + label | ~1.5-9 ms |
| check / radio | toggle (one glyph) | 1 | 35-50 ms (field) |
| input | keystroke | ~2 cells | ~1.8 ms |
| list | selection move | 2 (XOR) | ~1.6 ms |
| list | scroll one line | 2 | ~83-90 ms |
| grid | edit one cell (compose+blit 1 row) | 1 | ~3-5 ms |
| grid | selection move (2 XOR rects) | 2 | ~1.5 ms |
| grid | 80-cell row compose+blit | 1 | ~14.7 ms |
| grid | full 20-row page | 20 | ~294 ms |
| grid | scroll one row (GFX_SCROLL + 1 composed band) | 2 | ~83-90 ms |
| canvas | frame, 1 moving sprite (one dirty run) | 1-2 | ~1-3 ms |
| canvas | frame, 2 sprites (dirty bands) | 2-4 | ~2-5 ms |
| canvas | frame, PONG's 3 colours, VGA (measured, 400 frames) | 1-4 (mean 2.04) | ~1-5 ms |
| card | switch (full-card repaint, text-heavy CGA card) | ~1/row | ~0.3-1.2 s |
| card | first paint, fully lettered CGA 640x200 (19 rows x 80 cells) | 19 | ~1.41 s |
| card | first paint, fully lettered Hercules 720x348 (35 rows x 90 cells) | 35 | ~2.88 s |
| card | first paint, fully lettered VGA 640x480 (52 rows x 80 cells) | 52 | ~2.62 s |
| alert | raise + dismiss | ~8 | ~30-40 ms |

**The canvas rows are COUNTED on a machine** by `tests/weavegame.py`: PONG
under MartyPC, reading the frame and blit counters `WEAVE.WSM` keeps in its
own state block (§6.10.4), over the first second after Serve. On a
5150/CGA: **17.7–18.7 fps at `start(18)`** — one frame a tick — and
**1.00–1.06 gfx calls a frame**; Hercules 18.6 fps and 0.95; a VGA MartyPC
with the palette on, 2.84–3.17 (§6.10.7 has both readings and why they
differ). In that window PONG has one MOVING sprite and two still ones, so
it is the one-sprite row; in a rally the computer's paddle moves every
frame the ball is coming, which makes it the two-sprite row from then on —
still modelled, not counted. Those figures are MartyPC's, which is a model
of the machine and not the machine (docs/FIELD-MACHINES.md): what it settles
is the CALL COUNT, which an emulator is exact about; the milliseconds wait
on the 5150 (WEAVE-PLAN §4.2).

A change that moves a row of this table upward is a regression against a
documented number, not a neutral refactor — PERFORMANCE.md Part 5's
discipline, applied to the family as a table rather than a hope.
