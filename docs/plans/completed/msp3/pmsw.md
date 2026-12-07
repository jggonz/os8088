# kern_mega size pass 3: pmsw

Owner of `kernel/mega.inc` lines 1-3062 at the base (`1246e1a31`, the
brief on `33356f648`): the state, the switch in (`mega_enter`/`mega_enterf`),
the GDT/LDT/IDT build, `mega_idt_gate`, `mega_irqrom`, the software-vector
calls (`mega_swv`/`swc`/`i21`/`swok`/`irv`), the reflection caps
(`mega_capon`/`capoff`), the keyboard (`mega_leds`, `kack`, `k09`, `i16`),
the BIOS-service and exception stubs, and the fault path (`mega_fault`,
`report`, `fkill`, `fattr`, `fbown`, `fown`, `fkmsg_mk`, `fkdo`). Not
`mega_svc_lo`, `mega_r286` or `mega_svc_back`, which are pmsvc's. Branch
`msp3-pmsw`. The brief is [BRIEF.md](BRIEF.md). It took up pass 2's
DEFERRED items for this range: `mega_tell` and `mega_capon .pair` from
[../msp2/pmcore.md](../msp2/pmcore.md), and `mega_bgdt` (DEFERRED 2) from
[../msp2/bootonce.md](../msp2/bootonce.md).

The large item was **`mega_k09`**. It still walked its own if-chain in the
order it had grown in: the commonest key reached its store past most of
the chain, and NASM had widened eleven of the jumps to `jncc +3 / jmp
near`. The tables' build in `mega_enterf` was the second item: it went one
entry at a time through code that a block copy does in a few instructions.

## BASE AND TIP

Assembled, never estimated. Both sides were built with `make mega`'s own
`nasm` flags (`-DKERN_BIG -DKERN_MEGA -DKZIP -DKZ_SECS=0 ...`) at one build
number. The base is a `git archive 1246e1a31` built against this tree's
`build/megak/`; `tools/os88rdiff.py kernel 1246e1a31 . -D KERN_BIG -D
KERN_MEGA -D KZIP ...` agrees with that build in every section. The tip is
`build/megak/kernel.map` from `nice make -j1 mega`, read by
`/tmp/msp3/secs.py`.

| kern_mega | base | tip | delta |
|---|---:|---:|---:|
| `.text` | 45,231 | 45,211 | **-20** |
| `.bss` | 5,217 | 5,217 | 0 |
| `.cold` | 52,576 | 52,392 | **-184** |
| `.mega` | 24,848 | 24,720 | **-128** |
| `.lowbss` / `.vgabuf` | 5,602 / 336 | 5,602 / 336 | 0 |
| `.boot2` / `.ovl` / `.boot3` | (equal) | 3,354 / 3,274 / 6,230 | 0 |
| resident (`.text`+`.bss`+`.cold`+`.lowbss`+`.vgabuf`+`.mega`) | 133,810 | 133,478 | **-332** |
| conventional after the switch (`.text`+`.bss`+`.lowbss`+`.vgabuf`) | | | **-20** |
| above 1MB after the switch (`.cold`+`.mega`) | | | **-312** |
| `KERN_SIZE` at boot / kernsize footprint rung | 141,312 / 61,952 | 141,312 / 61,952 | 0 (no rung crossed, and the bytes are real all the same) |
| `.text`+`.bss` of the 64KB window | 50,448 | 50,428 | -20 |

**`/tmp/msp3/base-secs.txt` says `.text` 45,219 for the base.** That is 12
bytes below what the base's own source assembles to here at this tree's
build number. Measured against that file the tip is -8 `.text` and -320
resident. The one-build-number figures above are the ones to quote. The
other sections agree with that file exactly.

**`.mega` fell into no pad.** It ends on a `sectalign 16`. The routine
deltas inside it sum to exactly -128, and both 24,848 and 24,720 are
multiples of 16.

**Module images: unchanged.** `/tmp/msp3/mods.py build/megak` gives a total
image of 116,807, and rdiff shows no module routine changed: only the
`MOD_STAMP` equ moved.

**kern_big, kern_small, kern_emu: byte-identical.** `os88rdiff` with
nothing, `-D KERN_SMALL` and `-D KERN_EMU` reports every routine "same"
and none at an odd shift (4,674 / 2,639 / 4,674). kern_big's and
kern_emu's `kernsize --json` match `/tmp/msp3/base-big.json` and
`base-emu.json` in every field. No line of this range assembles outside
`KERN_MEGA`.

## TAKEN

Per routine, assembled (rdiff), kern_mega only.

| routine | section | bytes | what |
|---|---|---:|---|
| `mega_enterf` | `.cold` | 521 → 417, **-104** | The tables are built as blocks: zero-fill `[mega_ldtn]*4` words, copy bootstrap entries 08h-28h (20 words), the IDT alias to 38h, the identity entries in one loop, and the LDT descriptor to 18h and to `MEGA_SEL_LDTD` with the type byte poked (an `%if` asserts the layout). The IDT is an inline `call mega_idt_gate` loop over BL. `old08`/`old09` are four `movsw`. The KBD_I15 arm is `movsw`/`xchg`. `lgdt` runs directly. The refusal path keeps AX = `MEGA_RAM` across `toast_show` for `mega_rung`. The conventional-tables path drops a BX/BP save that `mega_enter`'s contract never promised (-4). |
| `mega_idt_build` | `.cold` | 13 → 0, **-13** | gone: the loop is in `mega_enterf` |
| `mega_idt_gate` | `.cold` | 247 → 204, **-43** | `imul` for the stub offsets, the IVT read through DS = LOW0, the `k_dsel` test hoisted, `cmp ch,0xA0`, the pair arm reading the access byte through DS = LDTD, and one shared `.code` tail |
| `mega_irqrom` | `.cold` | 95 → 71, **-24** | high-byte compares; the 0x71 arm after the range chain, so it can fall in; the result by `xchg ax,dx`; CX clobbered (both callers reload it) |
| `mega_bgdt` / `mega_nullidt` | `.text` | 32+6 → 24+8, **-6** | The bootstrap GDT's base is a constant. `mega_bz8` labels its eight zeros, and `mega_nullidt` is an `equ` to them: the 286 reset's null IDT is those zeros, read the same way |
| `mega_capon` | `.text` | 148 → 135, **-13** | `mov bl,0x22*4` and int 33h's cell as two stores |
| `mega_r15` | `.text` | 51 → 50, -1 | `[ss:bp+6]` → `[bp+6]` |
| `mega_swc` | `.mega` | 89 → 82, **-7** | both `xor bh,bh` gone. BH = 0 comes from the selector just loaded into BX, and an `%error` holds `MEGA_SEL_LOW0`/`MEGA_SEL_KDATA` < 100h. The rest is `[ss:bp` |
| `mega_i21` | `.mega` | 81 → 78, -3 | `[ss:bp` → `[bp` ×3. It now starts at an EVEN offset (0x82; it was 0x89) |
| `mega_swok` | `.mega` | 39 → 37, -2 | the access byte alone: `mov al,[si+5] / and al,0x98 / cmp al,0x98` |
| `mega_leds` | `.mega` | 45 → 43, -2 | `mov ax,[0x16]` (AH = 40:17), then 40:97 edited in place |
| `mega_k09` | `.mega` | 733 → **645, -88** | Re-laid so every target is in short range. `.plain` tests `0x53` first, so most keys leave on one compare. `.f1112` sits after `.cad`'s jump, `.eoi2` is inline, and `.pad` starts at `cmp bl,0x53 / ja .eoi2` |
| `mega_i16` | `.mega` | 162 → 160, -2 | the dispatch ends `jne .out`, the store falls in, and the readers follow the `iret` |
| `mega_tell` | `.mega` | 11 → 7, -4 | The shipped one is `test` + `jz` to `mega_fkmsg_mk`'s `ret`, sitting in front of `mega_fkdo`, so a closed package falls in. MEGA_DIAG keeps its own `mega_tell` and the call. This is pass 2's suggestion done one better |
| `mega_fault` | `.mega` | 31 → 29, -2 | `[ss:bp` |
| `mega_report` | `.mega` | 103 → 94, -9 | `scasw`/`inc di` stepping over the fixed text, and `[ss:bp` |
| `mega_fkill` | `.mega` | 477 → 474, -3 | the vector's bit is shifted into CF (`inc cx`, `shr ax,cl`, `jnc`), and `[ss:bp` |
| `mega_fown` | `.mega` | 135 → 133, -2 | a match returns through the existing `.ok` |
| `mega_fkmsg_mk` | `.mega` | 75 → 71, -4 | `xor al,al / stosb` ends the string, and `[ss:bp` |
| (layout) `fsx_rlist` | `.mega` | 194 → 191, -3 | NASM relaxed one of its jumps once the code above it shrank (not my code) |
| (layout) `fsx_rupf` | `.mega` | 187 → 190, +3 | the opposite, same cause |

Twenty-two `[ss:bp+n]` in the range became `[bp+n]` (BP addresses SS by
default). Each is 1 byte smaller and loses a prefix, and the comments were
realigned.

**Cycles, the hot paths.**
* **`mega_k09`** (IRQ1, every key) was modelled with 286 clocks, one
  figure per instruction (jcc taken 8, not taken 3; the model is
  `c286.py`, over the listing). Over all 39,936 modelled paths through
  the routine **no path is slower**. The total is 14,799,080 →
  13,432,884 clocks, -9.2%. A plain make code saves the most, because it
  now leaves after one compare.
* **`mega_i16`**: AH = 05h was `je` taken (7) and now is `jne` not taken
  (3). Every other function on that compare was `je` not taken + `jmp`
  (3+7) and now is `jne` taken (7). The readers' branches are unchanged.
  Faster or equal on every path.
* **`mega_i21`**: three prefixes fewer, and it is now at an even offset.
* **`mega_tell`** (ui_task's idle check): the quiet path is the same
  `test`/`jz`/`ret`. The fault path drops a `call`/`ret`.
* **Parity.** The hot runs shift by even amounts: `mega_kack..mega_k09`
  -14, `mega_kbase..mega_i16` -102, `mega_ss..mega_nmi` -104,
  `mega_fkdo..fsx_rlist` -128 (this includes `mega_svc`'s run),
  `.text`'s `mega_capoff..kbld_blob` -20 and `.cold`'s
  `mega_pcin_x..cold_kretf` -184. The odd runs are `mega_idt_gate` (boot
  and vector sets), `mega_enter`/`mega_capon` (boot, reflection set-up),
  the fault reporters, and `fsx_rsvcf..fsx_rupf` (-131; see CROSS-FILE).
  `hotpar` does not gate kern_mega, so these were checked by hand.

**No int 13h call and no reflected interrupt was added.** No change is on
a disk path.

**Equivalence**, where no row reaches the case:
* **`mega_k09`**: a unicorn harness (`k09h.py`) ran the base's and the
  tip's own assembled bytes over scan codes, prefixes, shift states and
  buffer states, comparing registers, memory and port output:
  **486,400 runs, 0 differences**.
* **`mega_idt_gate` + `mega_irqrom`**: a 16-bit protected-mode unicorn
  harness with its own GDT (`gateh.py`) covered every vector against the
  IVT segment classes (kernel, the ROM ranges, the 0x71/0Ah redirect,
  pairs): **91,877 runs, 0 differences**. A planted mutant (`gatem.py`)
  was caught.
* **`mega_leds`**: 1,792 runs, 0 differences.
* **`mega_i16`**: 12,960 runs, 0 differences. A mutant was caught once each
  run used a fresh `Uc`, because unicorn does not flush translated blocks
  on `mem_write`.
* **The table build in `mega_enterf`**: proved by reading. The LDT
  descriptor's base and limit come from `mega_tset`.
  `MEGA_LDT_FREE0 == MEGA_GDT_N` is asserted. The zero-fill covers
  `[mega_ldtn]` entries, the GDT's included. The block copies take
  bootstrap entries 1-5 whole, and the identity loop writes every entry
  from 8 to `MEGA_GDT_ID`, as the old per-entry loop did.
* **The BX/BP save in `mega_enterf`**: by reading. After `.room`, BX is
  next written by the identity loop. BP is not read again in the routine,
  in `mega_tset`, `mega_vbaimf`, `mega_coldupf` or `mega_pmtail`.
  `mega_enter`'s documented contract already loses both.
* **`mega_fkill`'s CF test**: by reading. `BL` < 16 after the `cmp`, so CL
  = BL + 1 is at most 16 with no carry into CH. The last bit `shr` shifts
  out is bit BL. CX is not read before it is written on any path out
  (`mega_report` reloads it).
* **`mega_swc`, `swok`, `fown`, `fkmsg_mk`, `tell`**: by reading. Each is a
  single register or flag fact, stated beside the change.

**The 286 reset path** (`mega_r286`, pmsvc's) reads `mega_nullidt` for its
`lidt` before the reset. That label is now an `equ` to `mega_bz8`, eight
zero bytes inside `mega_bgdt` that nothing writes. The descriptor read is
the same limit 0 / base 0. The 86Box check is a 286-mega boot, then
Ctrl+Alt+Del and the PM→real returns of a Tracker session, with
`tools/os88box.py ... faults` empty.

**286 instructions in this range (the coordinator's review).** The whole
range has been `cpu 286` since line 229 at the base, and no new `cpu 286`
block was added. Each 286 instruction this pass ADDED, with why an
8086/8088 never executes it:
* `mega_enterf`'s `shl cx, 2` (zero-fill count). It comes after `cmp si,1 /
  ja .refuse` on `[mega_gwhy]`, and `mega_gateb` sets that to `mega_t86`
  ("No PM: 8086-class CPU") whenever `[cpu_tier]` < `CPU_286`. The same
  stretch already ran `lgdt`/`lidt`/`lmsw` at the base. The refusal path
  before that test was changed (AX kept across `toast_show`) and holds only
  8086 instructions.
* `mega_idt_gate`'s two `imul dx, ax, imm` and `push word MEGA_SEL_LDTD`.
  The routine already held `push word MEGA_SEL_LOW0` and `shl dx, 3` at the
  base. Its callers are `mega_enterf` past the same tier test and
  `mega_idt_gatef`, called only from `.mega` (`mega_swc`, `mega_ivt_sync`,
  `mega_m33go`), which runs in protected mode only.
* `mega_irqrom`'s `push word MEGA_SEL_LOW0` was moved, not added: the base
  had the same instruction in the same arm. Its callers are
  `mega_idt_gate` and `mega_irqromc` ← `megados.inc`'s `mega_drom_scan`,
  which itself uses `push word MEGA_SEL_LOW0` and `shl di, 2` on
  selectors.
* `mega_leds`'s `shr ah, 4` (the base had `shr al, 4`). `.mega` is
  protected mode only.
The `.text` changes that real mode runs on an 8088 (`mega_r15`'s `[bp+6]`
and `mega_capon`'s stores) are 8086 instructions.

## REFUSED

* **Inlining `mega_fkill` into `mega_report`** (≈ -4 `.mega`). The fast
  row `stkbalance` went red: it cannot follow the `lea sp,[si-4]` / `mov
  sp,ax` continuation once it is inlined. A declared banking routine would
  cost more than it saves.
* **`mega_kack`'s wait as `loopz`** (-2). `loopz` stops on ZF too, which
  shortens the 8042 timeout on a busy controller. That is behaviour.
* **`mega_capon .pair` with two `rep movsw`** (pass 2's ~-15). It came to
  +2 on paper once DS is swapped and restored around the copies, and the
  per-cell stores are still needed for the filter. The `mov bl,0x22*4`
  and int 33h stores were taken instead (-13).
* **`mega_rmidtr` aimed into `mega_bgdt+8`** (-6). That entry's first word
  is a limit of FFFFh, not 03FFh: the real-mode IDTR would change.
* **`mega_bgdt` into `.cold`.** It is a section move, worth zero.
* **`push imm` in `mega_i16`** (-2). It is +4 clocks on every int 16h.
* **`mega_r15`'s exit as `retf 2`** (-3). It returns different FLAGS: the
  caller's IF/TF instead of the iret frame's.
* **`mega_t08`'s midnight `inc ax` form** (-1). It is +2 clocks on every
  tick.

## DEFERRED

Estimated, for pass 4:

1. **`mega_bgdt` into the low `.mega` rung's scratch** (bootonce
   DEFERRED 2, est. -24 `.text`, about +30 `.boot2`/`.cold`). This pass
   took the part that needed no reader moved (a constant base, -6). The
   rest moves the 286 reset's null IDT (`mega_nullidt` = `mega_bz8`, inside
   `mega_bgdt`) with it, and the reset path is pmsvc's. It needs both
   owners in one diff.
2. **`mega_k09` further** (est. -10 to -20 `.mega`). The Ctrl/Alt/Shift
   make/break pairs could share one table-driven bit-flip. That needs a
   new cycle model per path, and the current layout is already faster on
   every path.

## WANTS THE OWNER

Nothing. No change is user-visible: the toasts, the keyboard's codes, the
fault line and the refusal are byte-identical in what they show.

## WANTS AN ABI BREAK

Nothing.

## CROSS-FILE

* **pmclaim**: `mega_zero8` (`mega.inc` ~16004) is unused. Its 8 bytes can
  be deleted, or it can become a second alias of `mega_bz8`.
* **pmsvc**: `mega_nullidt` is now `equ mega_bz8` (in `.text`, inside
  `mega_bgdt`). `mega_r286` reads it unchanged. A future `mega_bgdt` move
  must carry it. Also msp2/megados DEFERRED 6 (`mega_down`'s 386 arm and
  `mega_svc_lo`'s landing in a register, est. -10 `.text`) is still open.
* **The owner of `mega_tellf`**: it could absorb the shipped `mega_tell`
  (7 bytes) if its caller can take the far form. Est. -3.
* **`mega_fbuf`'s owner**: an `%error` holding the `MEGA_FB_*` spacing
  that `mega_report`'s `scasw` stepping relies on would belong beside
  those constants. I wrote it and removed it again, because it was in
  another owner's range. The stepping comment names the dependency.
* **Every other range: `[ss:bp+n]` is `[bp+n]`.** That is 1 byte each:
  about 161 more in `mega.inc` outside this range, 13 in `megados.inc`, 5
  in `ipkg.inc`, 3 in `winmod.inc`, 2 in `memory.inc`, 2 in `kernel.asm`,
  and 1 each in `fsx.inc`, `mouse.inc` and `wm.inc` (counted by grep). A
  BP-based address defaults to SS, so the prefix is always redundant. It
  is 1 byte each, and a hot site saves the prefix's fetch too.
* **`.mega`'s layout**: `fsx_rlist` relaxed by 3 and `fsx_rupf` grew by 3
  (NASM, both FSX's). This leaves `fsx_rsvcf..fsx_rupf` at an ODD shift
  (-131). The union of every agent's `.mega` savings decides the final
  parity, and the FSX real-mode bracket's sound/serial service is worth
  re-checking after the merge.

## ROWS TO RUN

Named, not run.

* **The switch, the tables and the IDT** (`mega_enterf`, `mega_idt_gate`,
  `mega_irqrom`, `mega_bgdt`/`mega_bz8`, `mega_capon`): `megatbl` (tables
  sized per machine),
  `megatmmem`, `megahma`, `megacaps`, `megapmmouse`, `megapiclose`,
  `megasbhold`, `megasbgap`, `megasndup`, `megacdrom`, `megadosp`,
  `megarmb`, `megarmb286`, `megarmbref`, `megarmbext`, `megahw86`,
  `megabrdg86`, `megargw86`, `megainst`, `megamod`, `megapkg`; and
  `mega-ringmove-tracker`, `mega-dosirq`, `mega-int0sweep`,
  `mega-hdtakeboot`, `mega-postboot` (tests/megaport.txt).
* **The keyboard** (`mega_k09`, `mega_i16`, `mega_leds`, `mega_kack`,
  `mega_r15`): `megakbtrip`, `megakbcodes`, `megaaltrdg`,
  `mega-kbdburst`, `mega-kdkbd`, `mega-deskkeys`, `mega-gbkeys`,
  `mega-vesakbd`, `mega-doscon`, `mega-kbdlayouttext-vga`,
  `mega-kbdlayouthiber`.
* **The software vectors** (`mega_swc`, `mega_swok`, `mega_i21`):
  `mega-dosvec`, `mega-dosregs`, `mega-dosirq`, `megaweavetrap`.
* **The fault path** (`mega_fault`, `report`, `fkill`, `fown`,
  `fkmsg_mk`, `tell`/`fkdo`): `megaflt`, `megaown`, `megatrap0`,
  `megaweavetrap`, and `win16ovr` on kern_mega.
* **86Box** (the 286 reset path and an AT BIOS, docs/86BOX.md): boot
  `build/mega.img` on `vm/` 286-mega, type, press Ctrl+Alt+Del
  (`mega_k09`'s `.cad`), and run `tools/os88box.py ... faults`, which
  must be empty. Then `vm/at286-picomem1` with Tracker playing (the
  irqrom/capon reflection), `faults` empty.
* **kern_mega on an 8088** (the refusal path, whose AX handling changed):
  one MartyPC boot of `build/mega.img` must show "No PM: 8086-class CPU"
  and a working real-mode desktop. grep found no registered row that
  boots kern_mega on an 8088.

## DEFECTS FOUND

None in shipped behaviour. Two comments were wrong and are corrected in
the commits:
* `mega_enterf`'s note said the LDT descriptor was stored by hand after
  the switch.
* SPEC.md named `mega_idt_build` in four places.
