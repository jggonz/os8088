# The technique catalogue

Every row below was taken (or priced and refused) in one of Elendilon's size or
speed passes: kernel size passes 1-24 (`docs/plans/completed/HANDOFF-KERNEL-SIZE*.md`,
`ksp10/`..`ksp23/`), kern_mega size passes 1-3 (`msp1/`..`msp3/`), driver size
passes 1-2 (`dsp1/`, `dsp2/`), apps size passes 1-2 and the shared rounds
(`docs/reports/APPS-SIZE-P*`, `docs/plans/HANDOFF-APPS-*.md`), and the speed
work recorded in [PERFORMANCE.md](../../../PERFORMANCE.md) and
[LAST-DROP-PERF](../../../docs/plans/LAST-DROP-PERF.md). The examples are
there so you can open the record and see the shape done right. They are not a
claim that the bytes are still there to take.

Each row gives its **mechanism**, an **example** (symbol, bytes), when it is
**refused**, and the **gate** that proves it. "Refused" matters as much as the
win. Most of a pass's bad proposals were rows somebody had already priced and
turned down: read [LESSONS.md](LESSONS.md) section 1 before proposing one.

Contents: [0 Currencies](#0-the-currencies--price-before-you-cut) ·
[K Placement](#k-where-code-lives-the-structural-levers) ·
[C Calls and frames](#c-calls-returns-and-frames) ·
[B Branches and flags](#b-branches-and-flag-answers) ·
[E Encodings](#e-encodings) · [D Data](#d-data-and-bss) ·
[A API table](#a-the-api-table-and-the-abi) · [M kern_mega](#m-kern_mega) ·
[H Heap](#h-heap-claims-and-ram-lifetime) ·
[P Packages and drivers](#p-packages-drivers-and-modules) ·
[S Speed](#s-speed) · [Z Parity](#z-parity-and-the-hot-list)

---

## 0. The currencies: price before you cut

A change is paid for in several currencies. Report each one on its own and
never sum across them.

| currency | what it is | measured by |
|---|---|---|
| **Resident kernel** | `.text + .bss + .cold + .lowbss + .vgabuf + .vga`, plus `.mega` on kern_mega. Measure on each of the four kernels | `tools/kernsize.py --json` absolutes (see SKILL.md step 2) |
| **The 64 KB window** | `.text + .bss` <= 65,536 (`KERN_CODE_MAX`). It cannot be raised | kernsize `segment` line |
| **Boot time** | blob (`.boot2`) sectors, priced in `int 13h` CALLS per geometry, about 200-400 ms each on a 5150 | `tests/unit/t_blobruns.py` |
| **Package/driver RAM** | image + bss is one heap claim, rounded to a 512-byte granule, plus the runtime claims no header shows | `os88pkg:`/`os88drv:` build lines, `tools/os88pkgsize.py`, `tools/heapmap.py` |
| **Disk** | the PACKED file, in clusters times the copies on every disk that carries it | `tools/os88diskuse.py --save/--diff`, all four geometries |
| **Time** | primitive calls, glyph cells, `int 13h` calls, cycles | PERFORMANCE.md Part 2, MartyPC cycles, `tools/os88hot.py` |

The rules every pass applied:

1. **Bytes, not rungs.** Sections round up to 512-byte rungs, so most changes
   move `KERN_SIZE` by zero. Refuse both "it crosses no rung, so it is free" and
   "it uncrosses no rung, so it buys nothing". Quote the per-section bytes,
   their SUM and kernsize's `accrued X/512` line, and call out a rung crossing
   separately ([KERNEL-MEMORY](../../../docs/KERNEL-MEMORY.md), "The price of a
   byte is a byte").
2. **`.text` -> `.cold` is not a saving.** `.cold` is resident. The move buys
   the 64 KB window and nothing else. Moving between `.text` and `.bss` is also
   zero, because the image rung is their sum.
3. **On kern_mega, RAM is RAM.** `.cold`, `.mega` and the module images run
   above 1 MB, and a byte there is worth almost a conventional byte. Price every
   section. `MEGA_RESIDENT` is the budget line, not the measure. msp3 saved
   about 5,960 bytes while `MEGA_RESIDENT` stayed at 61,952. A section move is
   zero RAM there too.
4. **Packed, not image.** 8086 code barely compresses (74% of DOS's LZ4 stream
   is literals). Zeros and repeats cost almost nothing. A removed code byte is
   about 0.85 of a disk byte, but removing a REPEAT often grows the file. Measure
   the packed file after every change and never infer it from the image.
5. **Three numbers, never one.** Report true reductions, section moves and their
   combination separately (HANDOFF-KERNEL-SIZE §4).
6. **Whole-kernel reassembly, never fragment arithmetic** ([LAST-DROP-BYTES §8.1](../../../docs/plans/LAST-DROP-BYTES.md)).
   A body's size is its map address to the next top-level label in the same
   section. Read the number off a build.
7. **A claim is not a section.** Per-instance claims (1 KB per open Disk window)
   never appear in kernsize. A module image rounds up to its claim granule: a
   saving inside the pad is 0 RAM, and one byte over costs 512.
8. **Compare at ONE commit.** The build number is the commit count and moves
   three bytes of `.text`. Compare section SIZES across commits, never md5s.

---

## K. Where code lives (the structural levers)

These levers are ranked by how often they paid. Pass 13: "whole-kernel agents
with a STRUCTURAL brief found most of the goal... by asking which population of
callers can reach a routine, and writing it there."

**K1. Boot-only body into the boot overlay or the blob.** If every caller is
boot-only, the body runs from memory that is given back after boot: `.ovl`
until the first mount, `.boot2`/`.boot3` until `mem_unblob_x`. It is the only
class of change that gives a `KERN_BUDGET` rung back. *Ex:* pass 1-2, 18 bodies,
`KERN_SIZE` -7,168. Pass 14, `vx_boot_x` into `.boot2`. *Refuse when:* any
post-boot caller exists ("no partial credit": `ui_task`, an ISR, a published
`OSAPI_*` slot, a pointer stored in a table). Also refuse when the ROUTE goes
through code the splash has not loaded yet (`SPL_RESIDENT`), when CS would be
stored from `.ovl`, or when a `cs:` string op is involved. The blob is full to
a few bytes, and a 14th kern_big sector was DECLINED for boot time. *Gate:*
prove the closure over the call graph by edge kind, not by reading. Then
`tools/os88ovlchk.py` with `tests/ovlrefs.txt`, `t_resident`, `t_blobruns`,
`t_canary` (the canary must still cross a head), and one floppy boot.
`buildmatrix` checks that every knob pair still fits the blob.

**K2. Delete the body instead of moving it.** `.bss` arrives zeroed, so an init
that only writes zeros is dead. *Ex:* `evq_init` (-22), `loader_init_x`.
*Refuse when:* a host row near-calls it. *Gate:* `t_bsssentinel`, plus the rows
that drive it.

**K3. Module-only code into the module.** If every caller is an on-demand image
(CTRL.DRV, EXTD.DRV, HIBER.DRV, DISKOPS.DRV ...) or the blob, the body leaves
resident. When several images need it, write a label-free `%macro` and expand
it per image with its own prefix. No new resident far entry. *Ex:* `DRV_ATTACH`
-266, Set Primary -606, `VID_APPLY` -206, `OSAPI_DRV_DLG` -98 (the slot rests
on `mod_gone`). *Refuse when:* the move makes a feature need the system disk
(that is a FUNCTIONALITY change: WANTS THE OWNER). Also refuse module-to-module
calls, names handed to kernel routines through DS, and a module that must be
held pinned across multiple instances. Count the claim KB the image gains.
*Gate:* `os88ovlchk`, `tools/os88mod.py`, a test with the module unloaded and
broken on purpose, and the module's rows.

**K4. Code only one POPULATION of callers can reach.** "Can only run while
module X is mounted": write it in X. *Ex:* the display-seam cuts into EXTD.DRV
entries, -330 resident. The one-card machine got faster. *Refuse when:* the
code is reached per frame, per press or under every `OSAPI_WM_CONTENT`.

**K5. A whole feature as an on-demand module** (the ON-DEMAND TEST, CLAUDE.md
Memory rule). Allowed only if the system disk is already required, or can be
required without interrupting the user. Only the menu item, its greying
predicate and the thunks stay resident. *Ex:* EXTD.DRV -851, CTRL.DRV loaded in
part. *Refuse:* the Standard File dialog and Cut/Copy/Paste (each would cost the
disk you are choosing on), and READ_SEQ (`mod_need` loads only from the boot
volume). *Traps:* a module must be pinned while entered; shed it, do not free
it. A window that outlives its image paints freed memory. Ship the drop path or
a `tests/moddrop.txt` line. See [ONDEMAND-PLAN](../../../docs/plans/completed/ONDEMAND-PLAN.md).

**K6. Data only a module or the boot reads moves out.** *Ex:* `DRV_TITLES`
expanded in the blob and CTRL.DRV (-77/-92). `ovc_buf equ BOOT2_PAD` (blob -164,
0 resident; its reserve must round to a SECTOR). *Refuse:* state that survives a
panel close by design, and tables a driver is handed by address.

**K7. Assemble code out where its guard can never pass.** For example,
kern_small publishes no driver class. Gate the code out and make each slot a
LABEL on an existing refusal stub, so that a later arm fails to assemble
instead of calling a refusal. *Ex:* kern_small voltake -418, xfile -607, planar
residue -352. *Trap:* a source census of `%ifdef` reads `%else` inverted. "The
reliable test is the LISTING."

**K8. Kernel feature -> package library behind a grant door.** *Ex:* the PWM
clip player became `apps/os88pcm.inc` (-493 both kernels). The `gfx_line` family
became `apps/os88gfx.inc` (kern_big `.text` -1,672, and the app-side rasteriser
is FASTER). Premise: code used only by apps that monopolise the machine should
not cost every machine RAM.

**K9. kern_mega placement:** see [M](#m-kern_mega).

Decision table for a section move:

| move | buys | sells | test before taking |
|---|---|---|---|
| `.text` -> `.cold` | the 64 KB window only | +2 bytes a far call; can cross a `.cold` rung | is the window actually tight? |
| `.text`/`.cold` -> `.ovl`/blob | footprint | blob bytes, boot calls; `.cold` -> overlay costs `.text` +6 (OVLGATE + SPLSTUB) | closure: every caller boot-only; the route is loaded |
| resident -> module image | footprint | image bytes, claim rounding, a far hop a call | the on-demand test, drop path, pin while entered |
| `.bss` -> `.lowbss` | the window | can cost a whole low rung | `.lowbss` accrued |

---

## C. Calls, returns and frames

**C1. Single-caller routine written in at its call.** Delete the call/ret, the
callee's banks (the caller often banks them already) and usually a CF answer
plus the caller's `jc`. Map every exit to the caller's continuation.
*Ex:* `vid_mono_text` into `vid_text` -18, `assoc_compose` into `dsk_docpass`
-10. *Refuse when:* inlining RELAXES short jumps around it (measured +3/+6/+9),
when a tool or test keys on the symbol (`mod_cfix`, `kbm_i15:`), when a module
also calls it, or when it falls into a frame with a different IF state. "Bulk is
not a method": a 245-candidate sweep was mostly alternate entries.

**C2. Callee banks no caller reads.** Read EVERY caller to the next write of
the register. If no caller holds a value across the call, delete the push/pop
and fix the `clobbers:` header. A body reached only through a rare API cell
need not bank what the cell already banks. This was the largest share of bytes
in passes 16-18. *Ex:* `menu_bent` -12, `dsk_rah_flush` -7. *Hazard:* the
`assoc_sweep` DI defect (a driver-table offset handed on as an app slot). Some
headers lie ("claims to preserve every register and spends BX"): read the BODY.
stkbalance cannot see a bank deleted while the register is live. *Method:* the
ksp19 clobber audit. Walk forward through jumps and INTO callees (a callee that
pushes and READS the register is a read), past cells by contract, and on `ret`
into every caller.

**C3. Package register contracts: callbacks save, helpers do not.** Only
kernel-facing callbacks keep a save, and only for what the kernel reads back
(W_PAINT's SI etc.). Document helpers as `clobbers ...`. *Ex:* DESKCAL -2,996
against an estimate of -1,500..-2,200. Calc "one register save for the whole
engine" (-24.3%).

**C4. The shared epilogue ladder (`kret_*`, `kretc_*`, `kretfc_*`).** A routine
that banks a suffix of the canonical push order ends `jmp kret_<first-popped>`.
That is 3 bytes for N pops + `ret` (SPEC.md §15.1.2). *Ex:* pass 2, 141 sites,
-485. *Cost:* a taken near jmp is 31 clocks MEASURED. *Refuse:* per run, cell,
pixel or glyph exits (the eleven per-run exits keep their pops), `.modc`, `.ovl`
and `.boot2`, and anything the splash reaches. *Gate:* `t_resident`,
`t_asmrules` `crossed_pops`, stkbalance base vs tip. A dead rung label goes red:
delete it, never exempt it.

**C5. The shared prologue ladder (KENT).** `call kent_di` IS six pushes; `kent_bp`
adds BP; `kentc_*` are the `.cold` twins. 3 bytes against 6-7. *Cost:* ~95 cycles
a call. *Rule:* use it once per operation, window, menu or icon. Never per glyph,
run, span or pixel, nor in the mouse ISR, cursor, scheduler or API cell. *Refused
by the owner:* the damage-repaint path (priced per WINDOW). *Hazard:* a GAP
register (one KENT saves that the old prologue did not) must not be an OUTPUT.

**C6. Package pop ladders: price on BOTH numbers.** `OS88_POPLADDER`/`OS88_PUSHER`
(SPEC.md §20.5). Measured: 6+ pops pays RAM (Paint image -125) but grows the
file (+54). 4-5 pops loses on disk. Take it on cold paths only, and quote both.
Re-measure old "grows the file" refusals now that the E8 filter exists (P3).

**C7. Shared tails.** If your pop run + `ret` equals another routine's, jump to
it. A `jmp` writes no flag, so CF answers ride through. Also: jump into another
routine past its save when the frame is identical. *Refuse:* `%ifdef`-dependent
targets (stkbalance reads source), and a shared exit that reorders a store
against a scan.

**C8. Fall-through setup entries.** When N callers write the same 1-3
instructions before `call X`, write them once as `X_y: <setup>` falling into X.
*Ex:* pass 14 fold, twenty entries, -94. *Conditions:* nothing falls into X
from above on any kernel, and the setup is adjacent to the call.

**C9. Delete the thunk in the middle.** `.text` -> far thunk -> near call ->
`retf`. If the body has no near caller, end it in `retf` and land the far call on
it (SPEC.md §2.6.1). 4 bytes and 33 cycles a crossing. Cold-side trampolines
(`ct_cw_X`) pay `2N - 6` for N far sites (SPEC.md §2.6.2). *Gate:* the
`os88ovlchk` return-kind rule.

**C10. Shim -> API cell or hop.** `cw_X equ apic_X` when the routine is already
published. Use a generic `call bp / retf` door (`cw_mem_disp`) for a single-site
shim, or a hop device (`CPXK`/`CPXC`, `fdt_go`, `EXK`, `KGO_PAIR`).
"**The gate is the ROUTINE, not the call**": BP dies at the site, so the routine
must not owe BP to ITS caller. Never publish a cell to make this work.

**C11. Tail calls**, and `FDXJ`-style macros where the tail is legal on one
image and not another. *Refuse:* a far frame that a tail cannot build in order.

**C12. Merge near-identical bodies** with the difference passed in a register
(`dskw_xclus`, the next-cluster step in BP, -45; one occlusion walk with the
subtract routine in DI, -46 and faster). *Canonical refusal:* `wm_lk` and
`fpg_arm` are seven byte-identical instructions, but "the two jump targets ARE
the semantics". Merging them would have shipped a recursive `gfx_lock`. The grey
fill and pattern fill were built as one function and REVERTED (+33% on VGA).

**C13. A shared helper that trades cycles for bytes: count the sites first.**
`rect_get`/`rect_put` (+99/+173 cycles): every site was counted with execution
breakpoints over eleven scenarios. The owner took only the cold sites. `mod_needi`
was priced and refused (~-7 net for edits in 9 files).

---

## B. Branches and flag answers

**B1. Relaxed-`jcc` census.** Under `cpu 8086`, NASM silently expands an
out-of-reach `jcc` to `7x 03 E9 lo hi` (5 bytes). Find that signature in the
`nasm -l` listing on a jcc line. Fixes: a label on an existing `jmp` to the same
target already in short reach (0 new bytes, 5 -> 2); a trampoline per cluster
(`3n - 3`); or re-layout. *Ex:* pass 2 took 131 of ~147. *Rule:* count AFTER
the other batches land. *Refuse:* targets in different `%ifdef` arms, a 50/50
hot branch, and the mono dispatch on the 1bpp target.

**B2. NASM never shrinks a jump it once made long.** After other cuts bring a
target into range, only `short` written in the source collects the bytes. The
assembler then refuses the build if it stops fitting. This was ksp20's largest
share. The reverse also happens: an edit RELAXES other jumps. `os88rdiff` labels
a routine `relaxed`. After every merge, re-scan for relaxed jumps now in reach.

**B3. `jcc +2 / jmp short X` -> one inverted `jcc X`.** -2 bytes, faster both
ways.

**B4. Fall-through by reordering bodies** to kill a `jmp` to the next byte
(`EB 00`).

**B5. Shared exits by `equ`.** A label holding only `ret` (or `stc/ret`, or
`jmp kretc_di`) and reached by jumps alone becomes `.out equ neighbour.out`.
*Conditions, all checked:* it is reached by jumps alone on EVERY `%ifdef` arm,
the target exists on every build that assembles the jumper, and every jumper
still reaches it short. *Refuse:* a cross-file `equ` into a file another agent
is editing.

**B6. Hub sets.** Several `jmp kretc_di` (3 bytes) become `jmp short` (2) to
ANOTHER routine's identical `jmp kretc_di`. Choose hubs in reach on ALL FOUR
kernels. kern_mega's longer arms broke the first choice.

**B7. `CLC_OR_STC`.** It turns `clc / jmp .out / .no: stc` into `db A8 / .no: stc`:
falling in executes `test al, F9`, which clears CF. 2 bytes instead of 4.
*Refuse when:* any caller reads ZF/SF/PF/OF, or the answer is a package cell's
documented flags.

**B8. SKIP bytes** (`SKIPF1` A8, `SKIPF2` A9, `SKIPAL1` B0, `SKIPDL1` B2,
`SKIPBL1` B3, `SKIPAX2` B8, `SKIPCX2` B9, `SKIPCY1` 73) replace a `jmp short`
over 1-2 bytes. The skipped instruction becomes the immediate. -1 a site and
faster. Each macro names what it writes, and the site must prove that register
or flag dead. They are MACROS because `os88ovlchk` refuses `db` in `.cold`, and
stkbalance reads them as data. *Error tails as SKIPF2 chains:* the first label
entered is the code that stands, and a trailing `cbw` needs every code < 80h.

**B9. Known carries.** Delete a `clc`/`stc` that every arrival already
guarantees (`jnc`/`jae`/`ja` arrive CF=0, `jz` after a logic op arrives CF=0).
"A census is a candidate list, not a proof."

**B10. The compare IS the answer.** Return the flag the arithmetic already left:
`cmp al, 1 / cmc`, `cmp word [x], 1 / sbb ax, ax`. *Hazard:* a frozen contract
may promise other flags, so list every flag difference.

**B11. One unsigned compare for a range.** `sub lo / cmp n / jbe`, with the
adjacency pinned by `%error`.

**B12. Compare chain <-> table, by measurement.** A word table instead of 48
compare/branch pairs (DOS INT 21h, -164 and faster); `OSAPI_SEG`'s 535-byte
ladder became a 25-byte dispatcher (-135). The converse: a table-indexed thunk
lost to 10-14-byte stubs. Order dispatch by verb number so the top verb doubles
as the range test.

---

## E. Encodings

The 8088's floor is `max(clocks, 4.34 x instruction bytes)`, so a shorter
encoding is usually faster too. "Usually": pass 1 measured three cases where it
was not. Measure hot ones.

- **`cbw`/`cwd`** for `mov ah,0`/`xor ah,ah` when AL < 80h is PROVED (an index,
  a kind, a code). *Trap:* `cbw` sets no flags (a Mines hang).
- **`xchg`** for `mov` when the source is dead. `xchg reg, [mem]` stores and
  reads in one.
- **Accumulator forms** (`mov al, [x]` is 3 bytes).
- **Word immediate -> byte form** on a register half (`and cx, 0x0FFF` ->
  `and ch, 0Fh`) where the high flags are dead. *Refuse:* where the
  displacement grows by the byte the immediate saves.
- **`and word [x], 0`** for `mov word [x], 0` (-1) where the flags are dead.
  *Refuse:* contracts that preserve flags, and per-entry loops (+11 clocks a word).
- **`inc`/`dec` byte flags** where the writers store only 0/1. *Refuse:* wrap
  risk, racing arms, and a "heal on next store" property you would lose.
- **`lea`** for `mov + add` when no flag is read. 8086 has no `[si+di]`. A sum
  of two section-relative labels assembles WRONG silently in `-f bin`.
- **Byte `mul`/`div`** when the range allows (`div cl` + `cbw`). Teach any row
  that pattern-matched `div cx` the new spelling, and re-break it.
- **Carry arithmetic instead of branches** (`sbb ch,ch / inc ch`, `neg/sbb/and`).
  SALC and AAM-with-12 are not V20-safe. Check small domains exhaustively.
- **String ops and `xlatb`** (`stosw` for ordered stores -24). `rep` needs
  ES = DS proved. A `cs:` override on a `rep` op is lost after an interrupt on an
  8086/8088: never use one.
- **Segment idioms.** `push cs` + near call for a same-segment far entry
  (`TEXTCALL`/`COLDCALL`), but `push cs` is refused in `.cold`. Use
  `push ds / pop es` where DS is PROVABLY kernel data (pass 22: kern_mega -38).
  Use `les` for a far pointer pair. On kern_mega CS is read-only: no
  `mov [cs:x]`, and `push cs / pop ds` gives a read-only DS (`t_cswrite`).
- **Hold values in registers or on the stack instead of `.bss`** (`fm_scrollpaint`
  -28 `.cold` -6 `.bss` and ~-120 clocks a scroll). Store a register already
  proved zero.
- **Pin every relied-on invariant with `%if`/`%error`** (`LZB = LZ4 + 1`,
  `FM_PEN_X < 7`, CH = 0 in `FM_ROW_H`). A silent layout assumption becomes a
  build error.

Refused peepholes worth knowing: `scasw`/`cmpsw` on a stray ES (a read of A000
loads the VGA latches), XOR of two relocatable labels, `push word [x]` restoring
a neighbouring byte, and `shr` for `sar` where a value can be negative ("SIGN,
not parity, separates the forms").

---

## D. Data and `.bss`

**D1. Size `.bss` to its use.** BPB bank 64 -> 32 a volume, a one-plane cursor
save-under with no VGA, per-module slot blocks instead of a `MOD_NENT` cap.
*Rule:* "a size was set for a reason: find the reason before you shrink it". A
stack is "the last thing to trim on an estimate". Measure the water
(`tools/stkwater.py`, `tools/stkdepth.py`) first.

**D2. Unions of transients with disjoint lifetimes.** *Ex:* `font_run`'s glyph
table with the icon renderer's scratch (-196), `vga_p4tab` over `gfx_pairtab0/1`
(-505, a measured +2.6% speed trade the owner took), `fm_dgx` IS `fm_pressx`.
*Prove* the lifetime: the gfx lock, the task, suspension to the event loop, a
package callback in between. A mechanised call-graph walk helps if it names its
blind spots. Put a fit `%error` at the union. *Refused on lifetime:* `snd_xlat`,
`wm_clip_tab`, `inst_icobuf` as `dsk_ico`, and UI text buffers (they nest).

**D3. Side tables absorbed into the record.** On an 8088 a record field is the
same `[bx+disp8]` as a side table, without the `div` to find the index:
`WIN_SIZE` -600, and faster.

**D4. A twin already holds the value; derive a flag from existing state.**
*Ex:* `[vid_ext]` is `[vid_planes] > 4` (-22, then -82 folding the tests).
*Refuse:* when the source moves at a different moment (`vid_kind` changes before
`vid_apply`).

**D5. Delete unread outputs, fields and stores.** Grep `tests/` and `tools/`
first, because rows read kernel internals.

**D6. Deletion hazards no name-grep sees:** a neighbour's WIDER store over a
pad, a host reader's hard-coded displacement (`tests/dtfield.py`), a published
debug pointer block, and a stale row mirror of a constant.

**D7. Art and constants as row runs or computation** (icon art 744 -> 135).
*Refused:* string compression in the kernel (every consumer hands DS:SI straight
to `font_run`). Share identical strings and common tails.

**D8. Zero data out of progbits.** Use `resb` and zero it at copy or attach time
(msp3 shvid `.mega` -326, and faster).

---

## A. The API table and the ABI

Size passes freeze the ABI: `tools/abi.lock.json`, `apps/os88api.inc`,
`drivers/os88drv.inc`, `apps/cc/`, cell register contracts, package-read
layouts, module entry order and file formats. A saving that needs one is
recorded as **WANTS AN ABI BREAK** with its bytes and who it breaks, and
[ABI-BREAK-LIST](../../../docs/plans/ABI-BREAK-LIST.md) collects them for a
batched **flag day**. A flag day carries `PKG_FMT`/`DRV_VER` bumps,
`python3 tools/abilock.py --update "why"`, the C SDK in the same commit, every
package and driver rebuilt, and The Wire's catalogue republished. Old binaries
meet "Wrong os8088 version", which is why breaks are batched. Interfaces not
yet on `main` (new in the PR you are optimising) may change freely.

- **A1. Rare cells shrink.** Hot cells keep the 8-byte SLOT; rare cells became
  `push bp / call api_r<kind> / dw target` (-402), and later the `KDOOR`
  rare door (`int 81h` + index byte, 3 bytes, +222-228 clocks MEASURED: rare
  calls only). "A cell's size is not its contract."
- **A2. The inline cell:** a cell whose routine is one memory access IS that
  access (`2E <mov> [cbw] CB`). Fifteen cells -89, faster. Not on kern_mega (CS
  cannot be stored through).
- **A3. Fold an unpublished cell into a published one's reserved register**
  (`OSAPI_VOL_TAKE` is `VOL_ADD` with DX != 0).
- **A4. kern_small's refusal cells stay** (a second ABI is the failure SPEC.md
  §20.8 rule 4 prevents). Their BODIES can share one `stc/ret`.
- **A5. Gate first, size change second.** Before shrinking something whose
  misuse is silent, add the check (`t_clscf`: a `jc` after every
  `drv_cls_svc_x` call). The gate found a real missing test.
- **The renumber defect:** after any table renumber, grep `kernel/` for
  `KERNEL_SEG:` targets that are not labels. HIBER.DRV once carried cell
  offsets as literal equates and crashed. Use `apic_*` labels.

---

## M. kern_mega

kern_mega is kern_big's tree plus `kernel/mega*.inc`, built `-DKERN_BIG -DKERN_MEGA`
into `build/megak/`. Read [docs/BOCHS.md](../../../docs/BOCHS.md) before running
it. QEMU accepts code that faults on a 286.

- **M1. Price every section** (currency rule 3). Quote `MEGA_SIZE` (the
  persisting part of `.mega`, not the init tail), the module images unpacked and
  packed, `MEGA_CODE_KB` (1 KB pool granules above 1 MB) and `MEGA_RESIDENT` as
  the budget line.
- **M2. Protected-mode-only code goes in `.mega`** (`MEGA_SEL_CODE`); only
  real-mode-after-switch code may grow `tests/megaseg.txt`. A pure move is zero
  RAM under msp3's rule, so justify it by the window, the budget, or a refused
  machine (on an 8086 `.cold` stays conventional).
- **M3. PM-only DATA out of `.lowbss`** into the tables' tail behind its own
  selector (msp2: `mx_tab`, `mega_wtab`, `mem_sel`, `mega_ustab`, 1,184 bytes).
  Readers hold ES = the selector, so a wrong ES FAULTS instead of reading
  silently, and the offsets are `equ`s so a missed reader raises KeyError.
- **M4. Boot-once PM code under the DOS park's scratch** (`megainit.inc`): the
  scratch is written by nothing before the first DOS trip, so `.mega`'s
  boot-once code costs nothing there (msp3 -1,688). An `%error` holds
  `MEGA_ALL <= MEGA_SCR_OFF + MPS_SIZE`. msp2 had refused this under the old
  pricing rule. **Re-read refusals whose reason was a pricing rule that has
  since changed.**
- **M5. Gate developer diagnostics out of the shipped build** (`MEGA_E9`: `.mega`
  -1,069). Grep `tests/`/`tools/` for strings first. A user-visible toast is a
  functionality change.
- **M6. Delete far doors once every caller can call the body directly**;
  `COLDCALL` (`push cs` + near) for `.cold` -> `.cold`. Watch parity when a door
  goes.
- **M7. Module images are RAM: use CSDO runs, not near doors.** Load DS once per
  routine (`CSDO_ON`...`CSDO_OFF`). A near door shrinks the IMAGE and GROWS the
  packed file (six identical bytes pack to nothing; varying displacements do
  not). The owner chose the disk.
- **M8. 286 instructions only on a NAMED protected-mode-only path.** kern_mega
  still boots on an 8088 and stays real. There, 60-6F alias JO..JG, C0/C1 alias
  RET, and 0F is POP CS. "kern_mega needs a 286" is not the proof. msp3 audited
  629 sites and fixed an 8088 hang. Gate: the `mega8088` row.
- **M9. Instruction shrinks that paid on kern_mega:** redundant `[ss:bp]`
  overrides (143 bytes, 0 clocks), synthesized `jcc +3/jmp near` made short,
  tables for non-hot ladders, order-free walks run DOWN (`sub si, MX_BLKSZ / jnz`,
  a 5-byte tail instead of 9). Walks whose order is user-visible stay up.
- **M10. Stack depth.** `pusha` only in leaf or boot-stack routines with the
  depth stated. A call-free writer beat a called one that was +2/+4 deep on the
  allocator's branch.

---

## H. Heap claims and RAM lifetime

- **H1. Claim the bytes needed** with `OSAPI_MEM_P` (paragraphs; it rounds to a
  512-byte granule, SPEC.md §50.2.1). Claims start pinned. Use `MEMP_CONV` when
  the claim must stay conventional on kern_mega (PiXEL's code part faulted as
  data above 1 MB).
- **H2. Size a runtime claim from its content and hold it only while used.**
  The largest RAM wins of the apps passes, invisible in image+bss: Browser
  109 KB -> 16 KB, Chart 51 -> 19 KB, TeXpad 68 -> 32 KB, Telnet's 8 KB Zmodem
  stage claimed when the Save dialog opens, Paint's fill stack claimed with the
  tool. Tools: the zero-capacity `OSAPI_FILE_READ` probe (DX = KB needed, no
  I/O) and `OSAPI_MEM_REGROW` shrink-to-fit. *Hazard:* a new refusal path
  appears and must be graceful. Workers may not claim (SPEC.md §20.6).
- **H3. Movable or registered.** A claim is movable only with a relocation proc
  that updates every reference. Packages declare `OS88_REGION_MOVABLE`, plus
  `OS88_WORKER_RESTARTABLE` if they spawn workers (a region declaration alone "is
  INERT and reads as done"). `tests/movable.txt`, `tests/pins.txt`,
  `tests/megahigh.txt` and `tests/moddrop.txt` only shrink. Owner rule: "a
  pinned block must not blockade the free memory in the middle".
- **H4. The IVT lesson.** A relocation sweep of all 256 vectors rewrote an
  XT-IDE ROM's scratch word and the machine lost C: silently. Patch only what
  you own (the 16 hardware IRQs and int 33h).
- **H5. Cold init overlaid by bss.** The entry proc laid out as the start of a
  buffer written before it is read (Solitaire -198 bss, Tank, MIDIRack). Assert
  the overlay at assembly time. *Refused:* code in bss that a later mode
  overwrites, "too clever for 14 bytes".
- **H6. Alignment slack.** Let the rest of bss fill an alignment gap
  (`OS88_BSS_ALIGNED`). Do not hand-align a claim that guard 6b already aligns.
- **H7. A machine-wide store instead of per-instance copies** (the icon store:
  `.lowbss` -1,216, and the Disk window holds 64 entries lighter than 32).
- **H8. Worker stacks by measured class**, not worst case (PR #147: 7 -> 13
  slots for +128 bytes). Design from field floors: QEMU overstates SeaBIOS's
  `int 08h`.

---

## P. Packages, drivers and modules

Measure image, bss, packed file, runtime claims and clusters per disk times
copies. Take an item only if neither image nor file grows, unless a large
one-sided trade goes to the owner with both figures. Leave-one-out each hunk for
file bytes, because LZ4 deltas are not additive.

**Container (the biggest disk levers, mostly already built: keep using them)**
- **P1. Pack every rule** (`t_pkgzrules`). Use LZB only if it saves a cluster on
  a 360 KB disk the package rides, and never for a common-document opener (+541 ms
  per launch measured). `soak -k lzbclust` after any shrink. `--compress-if`
  writes PLAIN when the in-place margin does not fit.
- **P2. The E8 near-call filter** is automatic: all seventeen images, 114,457
  bytes. With absolute call targets, "factoring stops fighting the compressor",
  so re-measure factoring.
- **P3. `OP_ZFILL`.** Zeros in a part are neither shipped nor decoded. The
  motivation was CYCLES: LZ4 writes zeros at ~17 clocks a byte.

**Structure**
- **P4. Sidecars become parts** (owner rule: no required sidecars). Use
  `OP_LAZY` for content only one adapter or mode reads (1942: "only the adapter
  in use is ever read"). Optional, swappable or separately licensed data stays a
  file. Moving code into a part saves RAM, not disk (DOS HELP: -519 RAM, +204
  disk, HELP 0.44 -> 1.43 s: fine for HELP, never for a hot path).
- **P5. Attach/probe code given back** with `DRV_H_KEEP` (SPEC.md §51.1.3): put
  what may be dropped LAST and write the keep offset at +4 before returning from
  attach. SOUND.DRV keeps 6 KB/9 KB instead of 8/11. Guard every way in with a
  byte BEFORE the offset. It buys nothing above 1 MB. Update `DRVM_IMG_*`
  (`t_drvmem`).
- **P6. Resident driver + on-demand tool driver** (HDD.DRV/HDDTOOL.DRV: 8,152 ->
  5,121).
- **P7. C: split by FREQUENCY** with `ovl_*` (everything a keystroke touches
  stays resident). The toolchain already emits only the thunks a program calls
  and runs `ccpeep` (verified by `ccverify`): do not hand-rewrite what the
  peephole does.

**Data (the best per-package disk wins)**
- **P8. Generate computable tables at entry.** Ship a seed, half or quarter and
  quote the entry cost in ms at 4.77 MHz (flag > 100 ms to the owner). *Ex:*
  SAVER sine 0..64 mirrored (24 bytes of code), Gorillas image+bss -18.3%,
  KEYBOARD tables 2,140 -> 643 (and the keystroke got faster). Generators double
  as the checked source of truth and must refuse a stream that does not read
  back. *Refused:* where LZ4 already packs it (CP437 box glyphs), and derivations
  on a per-event path (+120 cycles a pitch).
- **P9. Re-encode content:** against the row above, delta, runs, plane pairs, each
  distinct cell once (DrMarco -32.9%). De-duplicating DATA buys RAM, but only
  ~3 bytes a copy on disk.
- **P10. Zero-only state LAST in a driver** (`OS88_STATE`), so the stamp strips
  it; `os88drv.py` stops at the 512 rung. Moving zero data to bss in a package is
  RAM-neutral and decode-cheaper.
- **P11. Strings:** never reword (WANTS THE OWNER). Share identical strings and
  tails. Tokenising LOSES under LZ4.

**Shared code**
- **P12. Opt-in include gates, default off** (`OS88UI_NO*`, `GFXE_NO*`, `FP_NO_*`,
  `OS88LINE_NO*`...). Find candidates with `tools/incsize.py <inc> <pkg.asm>`;
  an arm nobody asked for emits nothing. Build EVERY includer and `cmp` the
  untouched ones.
- **P13. One shared implementation instead of drifting copies** (`os88dec.inc`,
  `os88m83.inc`: "the two copies had DRIFTED three ways"). *Refused:* wrappers
  that LZ4 packs better duplicated (`OS88UI_CREL`: "the win is a kernel one").
- **P14. Gate out what an arm can never run** (APP_SMALL, `STIK_DESKONLY`,
  kern_small) rather than delete a feature. `t_appsmall` carries the floors.
- **P15. Module savings that change an immediate** (`MOD_MAX_KB`,
  `MODC_SIZE`): allowed when the instruction, its length and every resident size
  are unchanged. Prove it with `cmp -l` showing only those bytes differ.

---

## S. Speed

The cost model (PERFORMANCE.md Part 2, 5150): a small `gfx_*` call's FIXED part
is ~756 µs; an 8x8 glyph cell ~0.9 ms; a far API call 46.7 µs; a floppy
`int 13h` 200-400 ms; a displayed frame ~79,000 cycles. **A redraw is priced by
primitive calls, not pixels. A disk change is priced by calls, not sectors.**

**Draw less**
- **S1. Repaint only the damage.** `wm_paint_all` is itself a damage pass now
  (781 -> 629 ms on CGA). Any change that makes an operation call `wm_paint_all`,
  or repaint a whole content area where it repainted a band, is "the single most
  expensive mistake available". Count calls to it.
- **S2. Per-element keys:** redraw a tile, chunk or field only when its key
  changed (dock tiles, menu bar as one differing `font_run` span, `tm_quiet`'s
  hashes asked BEFORE taking the lock).
- **S3. Scroll by blit and draw only the exposed rows** (Disk window 262 -> 83
  ms). A scroll at an end stop does nothing.
- **S4. Invert instead of repaint** (XOR: old XOR new names the difference).
- **S5. Sub-rect restore and save-unders.** Put back only what was covered (2.01x;
  Word's menu close 521 -> 19.7 ms). "A term that is only true of some windows
  does not belong in a rect they all share."
- **S6. Narrow the walk, not only the draw** (Note Pad layout 404 -> 35
  iterations a keystroke).
- **S7. The cheap test first.** The idle UI loop went 2,485 -> 209 cycles a pass:
  one `[ticks]` compare before three tick-driven steps, one `[ui_post]` word
  instead of fifteen polls. Ask "has anything changed?" before the expensive step
  and before the lock.

**Write each pixel once**
- **S8. `font_run`:** text and its ground in one opaque write per cell. Padding a
  run with spaces IS the erase. Treat every blank-then-redraw as a defect on every
  adapter. Transparent text sites must fit SPEC.md §6.6.2 and
  `tests/textsites.txt` only shrinks.
- **S9. Compose a band off-screen and put it down with one `gfx_blit1`** (desktop
  cells flash 0 px; Paint's 1-bit picture 809 -> 36.6 ms). *Caveat:* composing is
  not free. "Every time this composer has been 'too slow', it has been one routine
  doing per-row what it could do per-shape". Per-glyph composition was a measured
  regression in the Desk Calendar.
- **S10. Store in the framebuffer's format** (Paint's canvas as planes: a repaint
  is a copy, 7.1x).

**Hoist fixed cost**
- **S11. Batch calls**, because the call is the cost (Task Manager graph 432
  `gfx_vline` -> merged fills, 333.9 -> 30.5 ms; `OSAPI_GFX_POINTS`).
- **S12. Hoist invariants** out of per-cell, per-row and per-pixel loops (row base,
  ink, clip test, MUL; `gfx_scroll` 1.49x). Follow the SPEC.md §5.7 per-call floor
  rules. Do not undo what a string op already computed (SPEC.md §5.7.1).
- **S13. Align content to the byte** (WF_SNAP). VGA wants it as much as mono.
- **S14. Pick the primitive by measured regime:** BLIT1 for 1bpp art, and do not
  quote per-pixel costs for an 8 px cell.

**Inner loops**
- **S15. Count instruction BYTES** and keep loop state in registers (line draw
  4.8-5.1x: "the pixel itself is 5% of the cost of drawing it"). Avoid memory
  operands (~30 clocks each), push/pop per row and a `call` in a row loop.
- **S16. `rep movs/stos`** for copies and fills (FTP ring 83 -> 17 clocks a byte).
- **S17. Unroll only where it clears its bytes** (`font_run` unroll REFUSED: -4.74%
  for +267 bytes and a rung). Tables win or lose by measurement (`ror bx,3` beat a
  4-entry table). For n >= 3, `mov cl,n / shl` beats repeated `shl reg,1`.

**Disk and devices**
- **S18. Trust CF, not AL.** The 5150's BIOS moved nine sectors and answered
  AL = 1: boot 39.9 -> 9.9 s once the kernel stopped re-reading.
- **S19. Multi-sector runs split only at hardware boundaries** (track or cylinder,
  64 KB DMA page, BX wrap). Retry per run, degrading to per sector. Cylinder reads
  save "the per-call ROM overhead alone".
- **S20. Simulate a cache against a trace before building it** (a 2-sector chunk
  was WORSE than no cache). Prefetch reads you know are coming. A speculative read
  is tried once, not laddered.
- **S21. Remove reads by fingerprint, not by trust.** Swap safety beats one call.
- **S22. Profile the whole path before optimising a driver** (FTP: 57% was outside
  the driver; 7 -> 30 KB/s). Yield rather than nap when the next segment is
  microseconds away (3c509 30 -> 330 KB/s). Word I/O only where `CPU_286` says the
  bus supports it.

**Knobs and degrade**
- **S23. `KHP_*` hot-path knobs** (`kernel/kernel.asm`, `tools/os88knob.py merge`).
  With the knob undefined the source assembles BYTE-IDENTICAL to what shipped;
  defined, it assembles the new body. `t_khpknobs` builds every knob on.
  [LAST-DROP-PERF §7](../../../docs/plans/LAST-DROP-PERF.md) is the ranked shelf.
  Taking one: `%define` it under its kernel, remeasure, run its rows and re-check
  `hotpar`.
- **S24. Degrade on measured capability** (`OSAPI_CPU_INFO`, SPEC.md §47): grey
  a FACT, never a guess.

---

## Z. Parity and the hot list

On a 16-bit bus (8086, V20/V30, 286) a word fetch at an odd address is two bus
cycles. An odd byte saved in front of a hot routine re-prices every word operand
in it. The 5150's 8088 does not care, but the other machines do.

- `tests/unit/t_hotpar.py` (fast row `hotpar`) pins each hot routine's ENTRY
  parity per kernel (kern_emu is not gated). `tools/os88rdiff.py kernel <base> .
  --hot '<re>'` / `--hot-file <f>` names the run boundary. Packages carry their
  own hot files (`apps/video/rdiffhot.txt`).
- Pair every odd change with a partner in the same inter-hot interval, or add a
  never-executed PARITY pad (`nop`; `.cold` refuses `db`). Record one-byte savings
  "held for parity" so a later pass can pair them. `disk.inc`'s `align 2` after
  `dsk_img16` swallows an odd delta from everything above it.
- **The hot list** (the briefs): per-pixel loops, the mouse ISRs, IRQ0/`sch_isr`,
  `sch_switch`, the API cell, `font_run`, the `gfx_blit4`/`gfx_blit1` per-run loops,
  `dsk_xfer`'s per-sector path, `ui_task`'s idle pass. On kern_mega also the
  reflection, `MEGA_PCALL`, `wm_pkgcall`, `sch_rhook` and the lincopy family.
  "Hot is narrower than it looks: a loop that runs once per file operation is not
  hot."
- **The speed rule** (ksp18): H1/H2 routines stay cycle-neutral or faster, with
  the count in the note. H3/H4 may cost under 1% of the named operation, with the
  figure. No change adds an `int 13h` call to any operation; name the scenario's
  call count before and after.
