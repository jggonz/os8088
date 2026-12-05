# msp3 agent "pmmem" - the pool, the LDT allocator and the tables' tail

kern_mega size pass 3 (BRIEF.md), agent **pmmem**: `kernel/mega.inc` lines
9199-12951 at the base `33356f648` - memory above 1MB: the pool and `mx_tab`,
`mega_lincopy`'s body (`mx_lcopy`), the LDT allocator, the selectors. Branch
`msp3-pmmem`, one round. The start was msp2/pmmem.md DEFERRED 1, 2, 4, 5 and
7. No ABI moved: no cell, no header, no structure a package or a driver reads.

## BASE AND TIP

`tools/os88rdiff.py kernel 33356f648 . -D KERN_MEGA`, assembled, per section
(the rest of kern_mega's sections - `.bss`, `.lowbss`, `.vgabuf`, `.ovl`,
`.boot2`, `.boot3`, every `.mod*` module image - did not move by a byte):

| kern_mega | `.text` | `.cold` | `.mega` |
|---|---:|---:|---:|
| `33356f648` | 45,231 | 52,576 | 24,848 |
| tip | 45,215 | 52,524 | 24,640 |
| **delta** | **-16** | **-52** | **-208** |

**-276 bytes of kern_mega**, every one of them code, and the ROUTINE SUM over
`os88rdiff`'s table says the same: **-276** (`.mega` is padded to 16 and
happens to land exactly; its sum includes `fsx_rupf`'s -6, a branch NASM
relaxed because my bytes left it in short range, and `mega_useg`/
`mega_iswin`'s +1 each, CROSS-FILE). Resident after the switch (`.text` + `.bss` + `.lowbss` +
`.vgabuf`, `kernsize`'s `mres`): **-16** bytes, inside the rung (61,952 both
ends, reported, not the point). `.cold` and `.mega` are above 1MB after the
switch and in `KERNEL.SYS` and the boot arena before it: -260 of both.

* **kern_big, kern_small and kern_emu: byte-identical.** Every line touched is
  inside `mega.inc`'s `%ifdef KERN_MEGA` (`os88rdiff` with no `-D`, `-D
  KERN_SMALL` and `-D KERN_EMU`: no section moved, no routine changed).
* **The tail did not grow**: `mega_npe` 1,278 both ends, `MEGA_MXT_SIZE` 1,280.
* **Parity**: every section's LAST run moves by an even amount (`.text` -16,
  `.cold` -52 - `mega_claimkbf`'s byte was taken partly to make it so, the
  980 routines after it were at -51 - and `.mega` -208). The 15 unchanged
  routines at an odd shift sit between my own edits (`mx_maxrunf`, `mx_kill`,
  `mx_relinst`, `mega_xmcls`, `mx_lcopyf`, `mega_vword`..`mega_cdin`,
  `mega_lincopy`'s 6-byte door, `mx_relallf`, `mega_a20s`, `mega_kbw`); none
  has a loop. `mx_lcopy` itself starts even now (odd at the base) and its
  only loop is `rep movsw`, whose speed is the data's alignment, not the
  code's. `hotpar` pins no kern_mega routine and is green.
* **`stkbalance`** over `kernel/*.inc`: the same 150 findings at the base and
  the tip, line for line (both knob configurations).
* `os88megaseg`: overhead 3,688 of the 3,763 `tests/megaseg.txt` allows
  (unchanged file).
* Gates: `make -j1 mega`, `make -j1` (fast tier: **56 passed, 0 failed**,
  `stkbalance`, `ovlchk` and `hotpar` among them), `python3 tools/checkdocs.py`.
  `MEGA_TRAPLOG=1` and `MEGA_DIAG=1` assemble.

## TAKEN

Bytes are per routine off `os88rdiff`'s table. Clocks are a 286's (the
machine kern_mega runs on), per call or per entry walked.

### 1. `mx_tab` at the tail's offset MX_BLKSZ, and its walks run DOWN (DEFERRED 1)

msp2's estimate was an `mx_next` helper; the cheaper answer was to move the
table. The tail's order is now the scratch words (`mega_npo`, `mega_npc`,
`mega_npw`, `mx_dmah`: 6 bytes), then `mx_tab` at offset **MX_BLKSZ** (10),
then `mega_ustab`, `mega_wtab`, `mem_sel`, `mega_ivts` - `%error`s pin that
the scratch fits below the first entry. An order-free walk is then

    mov si, mx_tab_end - MX_BLKSZ   ; the LAST entry
    ...
    sub si, MX_BLKSZ                ; ZF = 1 past the FIRST: offset 0
    jnz .loop

which is **5 bytes of loop tail instead of 9** (`add` + `cmp imm16` + `jb`),
**3 clocks an entry faster**, and leaves CF = 0 at the end, which took a
`clc` with it twice. DI/SI = 0 still means "none" (no entry is at 0).
Converted, each checked for ORDER: `mx_maxrun` (both walks), `mx_caps`,
`mx_alloc`'s `.tscan`/`.bscan`/`.bmov`, `mx_tokfit`, `mx_free`, `mx_relall`,
`mega_xmsel`, `mx_find`, `mx_compactf`, `mx_packupf`, and `.cold`'s
`mega_selfind`, `mega_claimregrowf`'s `.fnew` and `.hroom`. Each is a match
on a unique key (owner + selector, owner + name), an overlap test that
restarts on any hit, a sum, or a total release whose end state is the same in
any order.

**Kept UP, on purpose**: `mx_alloc`'s `.fscan` and `mega_xmwalk` (the order
is visible - it is the Task Manager's and `xmwalk`'s list) and `mx_chk`
(`OSAPI_XMEM_COPY`'s per-call check: blocks are taken from the bottom, so
the first match comes sooner upward). Other owners' walks are CROSS-FILE.

### 2. `mx_lcopy` (`mega_lincopy`'s body) - hot, and faster

* `mov es, bx` for `mov ax, MEGA_SEL_XB / mov es, ax` (BX is still XB after
  the door): **-3 bytes, -2 clocks a call**.
* `mx_lcopyb` (`stc` / `jmp .go`) is gone; `mx_cpmove` and `mega_bparaf`
  enter `mx_lcopy.go` with the direction already in CF (`shr dl, 1` off
  `MX_CPRISE` = 1, pinned by `%error`; `neg bp`): **one `jmp` fewer a copy,
  ~7 clocks**, and -3 bytes of entry.
* CF = 0 out is now the contract, so `mx_copy` and `mega_modhif` lose their
  `clc` after it (**-2 clocks** in `mx_copy`).
* `mx_chk` keeps its upward walk; its match path is `xchg ax, cx / call
  mx_key / xchg ax, cx` for `push ax / call / xchg / pop ax` (~2 clocks
  faster an owner-matching entry; -3 bytes with the tail), the fail path falls through the
  pops (`jmp` gone) and the success path pays one untaken `jc` (3 clocks).
  Net: no copy is slower; `mega_lincopy`'s per-byte loop is untouched.

### 3. The LDT allocator

* **One writer** for `mega_ldt_alloc` and `mega_ldt_alloc2`: the access bytes
  first, then a two-pass `.w` (limit, base, the 286's last word) stepping DI
  down 8 with CF as the pass flag (`cmc`/`jnc`, `lea` keeping flags). Both
  routines' frames are the same three words, so `mega_ldt_alloc` jumps into
  `.w` and the exit and failure tail are shared. **-33 bytes, no call added,
  stack depth of both unchanged** (an earlier version with a called writer
  was +2/+4 deep and was redone for exactly that). Under `cli` no one reads
  a half-written entry.
* `mega_ldt_free` zeroes the entry with one zeroed register (-4).
* `mega_ldttwin` (new, 19): the "is ES:BX's 24-bit base the same as the next
  entry's" test `mega_ldt2ds` and `mega_codesel` each spelled out
  (`mega_ldt2ds` 77 -> 58, `mega_codesel` 92 -> 78, push-immediate segment
  loads in both).
* `mega_ldtfreenf` (new, 9, FAR): "free CX consecutive selectors from AX";
  `mx_unsel` and both of `mega_claimregrowf`'s run loops call it (the latter
  through the same far hop the `mega_ldt_freef` door was, so no depth moved).
* `mega_xdesc` drops its `and di, 0xFFF8` (every caller passes a
  `MEGA_SEL_*` constant; doc says so): -3 `.text`.
* `mx_unsel`'s selector count for a run is `add cx, 15 / shr cx, 4` then a
  conditional halving per window size, the KB at most 15,360 so nothing
  carries: 83 -> 70.

### 4. Claims above 1MB

* **`mega_hiclaimf` / `mega_hifreef` are the bodies, far** - the two doors
  (`call` + `retf`) are gone and the callers in `memory.inc`, `disk.inc` and
  `mod.inc` already named the `f` labels: -20 bytes, **2 bytes of stack and
  ~20 clocks a call less**. `mega_hiclaimf`'s pin test is `or bh, bh`, a
  redundant `mov bl, MX_KOWN` gone; `mega_hifreef` pushes one register fewer.
* `mega_hiclaim2`: an inner `push cx`/`pop cx` it did not need (-5, -2 stack).
* `mega_modkeepf` builds its flag word with `rcr`/`rol` (-4); `mega_slotof`
  loses a `clc` the `shr` already gave (-1); `mega_claimkbf` loads the KB
  before the run test (-1; the doc now says what AX is on its refusal, the
  one caller restores AX either way; -2 with the earlier `clc`).
* `mega_xmsel` (DEFERRED 5, refused in msp2 for +2 stack): the window banked
  ON THE STACK and `mxs_lo`/`mxs_hi`/`mxs_len` deleted - -20 `.mega`, -6
  `.text`. **No depth added**: the two words are dropped before the
  allocator call, and while they are on the stack only `mx_kb` and
  `mx_istok` (leaves, no push) run - 18 bytes below the entry, under the
  allocator branch's 20, which is the routine's deepest at the base and the
  tip alike.
* `mega_claimregrowf` (DEFERRED 5): the three `mega_xmself` tails are one
  local `.xsel` (+2 stack on THAT branch only: 22 + 2 + 4 + `mega_xmsel`'s 20
  = 48, against the routine's own deepest, `.hpack` -> `mx_packupf` ->
  `mx_cpmove` -> `mx_lcopy`, at ~74 - unchanged); `mega_kregrowf` is a `stc`
  and a jump into the shared frame (29 -> 3); together 609 -> 567 `.cold`.
* `mega_claimhf` shares one exit (-4); `mx_dfree`'s owner range test is two
  compares (-4); `mx_cpmove`/`mx_cpflags`/`mx_pcut`/`mx_pcutr` take
  push-immediate segment loads and `mx_cpflags` builds its bit with `rcl`
  (-11, -2, -1, -1); `mega_xmwalk`'s record store is `stosb`/`stosw` (-3);
  `mx_maxrun`, `mx_caps`, `mx_alloc`, `mx_tokfit`, `mx_free`, `mx_relall`,
  `mx_find`, `mx_compactf`, `mx_packupf` are item 1.

### 5. Real mode (`.text`)

* `mega_a20t` returns the gate's state as `sub ax, bx / neg ax` (-3);
  `mega_a20`'s two early exits jump to `mega_a20s`'s tail and its end FALLS
  into `mega_a20s` instead of calling it (-4, and -2 stack).
* `mega_xminit` addresses `xm_svc` through DI (-3; its one caller,
  `mega_pmtail`, holds nothing in DI or AX across it).

### Stack, the claim paths (brief: a frame change needs the reasoning)

`tools/stkdepth.py` cannot walk the kernel's multi-section listing, so each
change was priced by hand against its routine's other branches (pushes per
path, call sites, leaf depth). Net, **no chain's deepest point moved down**:
`mega_ldt_alloc`/`2` unchanged (item 3), `mega_xmsel` unchanged at 20,
`mega_claimregrowf` unchanged (its `.hpack` chain), `mx_unsel`'s free loop
+4 on a branch whose routine continues into `mx_dfree` at 24 (unchanged),
`mega_hiclaimf`/`mega_hifreef`/`mega_a20`/`mega_hiclaim2` **-2** each. The
rate hook's verb (`mega_segaim` -> `mega_segown`/`mega_blkof`, SPEC.md
53.2.2's "~40 bytes") reaches none of the changed routines but
`mega_slotof`, which lost a `clc` and nothing else.

## REFUSED

* **`mega_ldtput`, a called descriptor writer** (-25): +2 stack in
  `mega_ldt_alloc` and +4 in `mega_ldt_alloc2`, and `mega_xmsel`'s and
  `mega_useg`'s deepest branch IS the allocator. Item 3's call-free writer
  took -33 instead.
* **`mx_chk` downward** (-4): `OSAPI_XMEM_COPY`'s check; slower on the
  common case (blocks low in the table).
* **`mx_alloc`'s `.fscan` and `mega_xmwalk` downward** (-4 each): the order
  is what `xmwalk` and the Task Manager show (WANTS THE OWNER if wanted).
* **`clc` after `mega_claimregrowf`'s `.aim`** (-1): it cannot fail for a
  claim's even selector, but the invariant is a package's argument, and
  `mega_claimkbf` gave the byte instead.

## DEFERRED

1. **`pusha`/`popa`** in the preserve-everything routines (msp2 DEFERRED 4,
   est. -70 `.mega`): `mega_claimregrowf`'s nine pushes are -18 `.cold` for
   +2 bytes at its base frame - on its deepest chain, so it waits for
   `stkwater` on a claim-heavy run (`megahuge`, `megashed`); likewise
   `mx_maxrun` (-5), `mega_modhif` (-3).
2. **`MXT_ES` at fewer places** (msp2 DEFERRED 2): `mx_chk` from `mx_copy`
   could take the tail held (-6, ~45 clocks a copy); `mega_rgnblk` is
   pmclaim's range.
3. **`mega_xmsel`'s re-aim through the shared writer** (-6): it would write
   the access byte too, clearing the accessed bit on a live selector - needs
   a reading of who tests it (no one, at a glance).
4. **`mx_pcut` / `mx_pcutr` as one routine with a direction** (~-20).
5. **The tail could take more** (msp2 DEFERRED 7): `mega_pcj`, `mega_fkq`,
   `mega_fkmsg` and the `mega_hz*` words are `.lowbss`/`.bss` read only in
   protected mode - not in my range (CROSS-FILE).
6. **`.text` data written before it is read** (msp2 DEFERRED 6:
   `mega_xsrc`/`_xdst`, `mega_bf*`): `kernel.sys` bytes only.

## WANTS THE OWNER

* Nothing user-visible changed. Hibernate images and DOS parks across this
  change are refused by the existing cross-build rules (the tail's ORDER
  moved, its size did not).

## WANTS AN ABI BREAK

* None new. msp2's two (SEG_AIM's stack figure as a number; 64 window rows)
  stand.

## CROSS-FILE

* **pmsw** (`mega.inc` < 9199): line ~194's comment names the tail's layout
  as "mega_ustab .. mx_tab"; it is `mx_tab` .. `mega_ivts` now.
* **pmclaim** (`mega.inc` > 12951): `mega_useg` and `mega_iswin` grew +1 each
  (`cmp si, mega_ustab_end` is an imm16 now that the label is past 127) -
  counted in my totals; `mega_xdescf` (a `.text` door, `.mega` callers) could
  go if `mega_xdesc` were far (-4); `mega_rgnblk` could take the tail held.
* **Every owner of an `mx_tab` walk elsewhere**, -4 each and 3 clocks an
  entry by item 1's idiom where the order is free: `mega_mxat`,
  `mega_xmrunf` (`.cold`), `megados.inc`'s `mega_dosclaimf`/`mega_dosparkf`
  walks, `snd.inc` 1247, `memory.inc`'s `mx_shedf` (ties: keep the order
  unless the pick is unique), `hiber.inc`'s `hbm_xplan`/`hbm_xruns` and
  `fsx.inc`'s `fsx_rxrows` (KEEP: their order is the image's / the copy's).
* **`disk.inc`'s owner**: two comments (lines 8209 and 9104) still name
  `mega_hiclaim`, the body's old near name; it is `mega_hiclaimf` now (code
  unaffected: the calls already named the far label).
* **bootonce**: `mega_mdesc`/`mega_hilin` (only `mega_coldupf` calls them)
  read as "changed" in `os88rdiff` only through the moved layout equs.
* **pmsw / megados**: `mega_pcj`, `mega_fkq`, `mega_fkmsg`, `mega_hz*` into
  the tail (DEFERRED 5).

## ROWS TO RUN

Named, not run. **Bochs** - everything that walks the pool, takes a selector
or reads the tail:

* the tables and the tail's new order: `megatbl`, `megaflt`, `megainst`,
  `megaown`;
* the pool's claims, frees, moves and walks (items 1, 3, 4): `megashed`,
  `megahuge`, `megaxmove`, `megacaps`, `megahma`, `megarehome`, `megatmmem`,
  `megamod`, `megamodcache`, `megahpk`, `megabrdg`, `megargw`, `megahw`,
  `megahwbig`, `megapxhuge`, `megapxhugez`, `megajw`, `megapfl`;
* `mega_lincopy` and `OSAPI_XMEM_COPY` (item 2): `megaxmove`, `megavidbig`,
  `megavidring`, `megavidtier`, `megavidv2`, `megasndup`, `megasbhold`;
* hibernate (run 0 carries the tail): `megahiber`, `megahibfull`,
  `megap2hiber`;
* the DOS trip and A20 (item 5): `megadosp`, `megadosroom`, `megahma`;
* windows, SUBs and code pairs (`mega_ldt_alloc2`, `mega_ldt2ds`,
  `mega_codesel`): `megapixel`, `megafont`, `megarmb`, `megarmb286`,
  `megaovl`, `megapkg`, `megahigh`;
* the harness readers of the tail (`tools/heapmap.py`, `os88sym.tail()`):
  the mega rows that read `mx_tab` through them.

**86Box** (`vm/286-mega`): boot, play a Video Player clip, start the C64,
open Paint and hibernate once - the A20 path, the reset route's selectors
and a regrow all run there. Any FAULT line is this change.

## DEFECTS FOUND

None in the shipped code. One in my own first draft, caught by the build:
an `%if I_RECSZ` assertion in `mega_slotof` cannot be evaluated there
(`instance.inc` is included after `mega.inc`); `hiber.inc` already asserts it.
