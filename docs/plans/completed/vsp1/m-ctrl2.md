# vsp1 agent "m-ctrl2" - CTRL.DRV in two parts: a plain core, a packed panel

Size pass vsp1, MODULES, round 2: a single item the owner asked for. Branch
`vsp1-m-ctrl2`, cut from `0a98cf033` (round 2's brief). It builds on round 1's
note (`m-ctrl.md`, Q1, route 2).

The owner's words: *"Control's two part: If it can come in at ~30, then that
is probably worth it. Maybe even at ~60."* The brief adds three conditions:
bring the resident cost on kern_big as low as it goes, never over 60, and the
gesture must not get slower at all.

**Verdict: COMMITTED at +12 resident bytes on kern_big** (`.cold`, nothing
else). That is under the owner's ~30. kern_emu +12, kern_mega +20, kern_small
-2. CTRL.DRV is 1,570 bytes shorter on kern_big's disks (-3 sectors), and every
disk that carries it gains 3 clusters (2 on 1 KB-cluster disks). The gesture's
read is the same request, and on its original placement it measured the same
3 `int 13h` calls, 11 sectors and 804 ms. The Control Panel's open pays a 221 ms
decode on the 4.77 MHz XT. As shipped, with CTRL.DRV's new placement on the
360 KB disk, the module-in is 37 ms faster overall; on the old placement it is
214 ms slower. Section MEASURED has the numbers.

## THE DESIGN (SPEC.md 2.8.7)

| file bytes | what |
|---|---|
| `0 .. MODC_SPLIT` | the image's first bytes, PLAIN. `MODC_SPLIT` is `MODS_SIZE` rounded up to a paragraph (kern_big 3,424; kern_mega 3,584), so up to 15 bytes of `.modu` ride plain |
| `MODC_SPLIT .. P` | the rest of the image (`.modu` and the `.modcb` zeros) as ONE raw LZ4 stream: T word first, filtered (the filter is 500 bytes shorter here), no `'CZ'` header |

- **The file is a plain file to everything else.** It starts with the
  module's `'O8'` header and carries no compression hint, so copies, the
  installer and `dskw_czknow`'s sniff treat it as bytes. The split is the
  word after the header's entry table. `tools/os88drv.image_unwrap`
  (`mod_two_part`) reads it there, and so does every host gate that wants the
  image: `t_pkg`, `os88rom`, `modkeep`, `mods.py`. Nothing on the machine
  reads it.
- **`mod_need`, panel row (`MOD_CTRL`).** The claim is the image
  (`MODC_SIZE`), and so is the read's capacity. The file is read to the
  claim's base.
- **`[dskw_trunc]` now cuts every module read.** It is set just before the
  read and cleared just after it, on every path. Every other capacity is the
  file's own size, so the settings core is still the only row that actually
  cuts.
  - A longer file (another build's plain CTRL.DRV) arrives CUT at the image
    size rather than overflowing the claim, and its stamps then refuse it.
  - No refusal path has a flag to clear any more, which paid for most of the
    cost.
- **`mod_need` keeps the bytes that arrived.** It `xchg`es them into BP where
  it used to compare them. `mod_check` already bounds every entry by BP and
  holds `MOD_H_IMG` to it, so a short read is still refused, one step later.
- **`mod_check`'s far call.** After the magic, version, id, build and stamp
  compare, and before `mod_cfix`, `mod_check` far-calls the core's
  `modc_unz`, for the panel row only. The call is `COLDCALL .unz` into a
  5-byte `push es / mov al, modc_unz / push ax / retf`. kern_mega's
  trampoline pushes the code half (`mod_cs`), which it shares with the
  arming loop.
- **What `modc_unz` does.**
  - It moves the stream up so that it ends where the image ends.
  - It expands the stream into `MODC_SPLIT .. U` through `OSAPI_DECOMP`'s
    cell, with ES:0 on the panel's paragraph. On kern_mega ES is a
    `MEGA_SEL_ODD` selector over `mega_s2segc(ES) + MODC_SPLIT/16`.
  - It answers BP = `MOD_H_IMG`, or BP = 0 to refuse.
  - A whole file (the ROM's copy on kern_big, or a plain CTRL.DRV under
    `PKGZ=lzb`) is left as it came.
  - It calls nothing in `.cold`, which `mod_cfix` has not fixed yet. The
    decoder's cell is in `.text`.
- **The settings core's row (`MOD_SETS`)** does not call `modc_unz`. It
  refuses a file shorter than `MODS_SIZE` at `.sized` (+4 bytes). That is the
  read compare's old job.
- **`.sized`'s floor** on a shortcut kernel is `modc_unz_end` (63 bytes on
  kern_big), where it was 16. `modc_unz`'s first checks run on whatever
  arrived, so they must have arrived. No module file is near 63 bytes. This
  costs 0 bytes: it is an imm8 either way.
- **kern_mega moves the stream by bytes, not words.** The core is the settings
  core's read, and the word move took kern_mega's core past seven sectors.
  It is now 3,582 of 3,584 bytes.

## BASE AND TIP

Resident, assembled (`secs.py` after `make`, `make small`, `make mega` and
`make emu`; build number 782 on both sides):

```
kernel         text     bss    cold     vga  lowbss  vgabuf     ovl   boot2   boot3   ksize    mres
kern_big      39890    5004   37389    2213    5358     336    2101    3271    8432   95744       -   (.cold +12)
kern_small    28929    2795   20450       0    2868       0    1484    3004    2400   56832       -   (.cold -2)
kern_emu      40065    4972   37253    2213    5358     336    2073    3267    8528   95744       -   (.cold +12)
kern_mega     45248    5227   50096       0    5602     336    3270    3163    6689  135168   61952   (.cold +20)
```

Every other column is unchanged. `KERN_SIZE` and `mres` are unchanged.
`budget-check`: kern_big has 5,120 spare, small 7,168, emu 5,120 and mega
6,144. megaseg reads 3,368 against 3,382.

CTRL.DRV (`mods.py`). Image = image + bss; file = on the disk.

| kernel | image | file | sectors (512 B) | 1 KB clusters | claim (512 B granules) |
|---|---:|---:|---:|---:|---:|
| kern_big | 18,773 -> 18,853 (+80) | 18,773 -> **17,203 (-1,570)** | 37 -> 34 | 19 -> 17 | 37 -> 37 |
| kern_emu | 18,727 -> 18,807 (+80) | 18,727 -> **17,186 (-1,541)** | 37 -> 34 | 19 -> 17 | 37 -> 37 |
| kern_mega | 19,159 -> 19,240 (+81) | 19,159 -> **17,576 (-1,583)** | 38 -> 35 | 19 -> 18 | 38 -> 38 |
| kern_small | 6,363 | 5,929 (packed whole, unchanged) | 12 | - | - |

The settings core (`MODS_SIZE`, the gesture's read) grows from 3,339 to
3,419 bytes on kern_big and from 3,501 to 3,582 on kern_mega. That is
`modc_unz` and its split word. Both are still **7 sectors**.

Disks (`disks.py`, against `tip-disks.txt`): every disk that carries
kern_big's, kern_emu's or kern_mega's CTRL.DRV gains clusters. No other disk
moves.

| disk | free clusters |
|---|---|
| `os8088.img`, `os8088-120.img`, `setup.img`, `setup-120.img` | +3 each (1,208 -> 1,211, 732 -> 735, 1,188 -> 1,191, 712 -> 715) |
| **`os8088-360.img`** | **27 -> 30** |
| **`setup-360.img`** | **11 -> 14** |
| `os8088-720.img`, `setup-720.img` (1 KB) | +2 each (40 -> 42, 29 -> 31) |
| `emu.img` | +3 |
| `mega.img`, `mega120.img`, `megasetup.img`, `megasetup120.img` | +3 each |
| the `debug-input*` / `debug-sound*` gate disks | +3 at 512 B, +2 at 1 KB |

## RESIDENT, PER ITEM (`os88rdiff 0a98cf033 .`)

| item | big / emu | mega | small |
|---|---:|---:|---:|
| `.sized`: the panel row claims and reads with the image's size (`or di, di / jnz / mov ax, MODC_SIZE`) | +7 | +7 | - |
| the settings core refuses a file shorter than its core (`cmp ax, bp / jb .fail`) | +4 | +4 | - |
| `[dskw_trunc]` set round EVERY module read (`inc`/`dec`, 8) instead of set in the SETS arm and cleared at `.rdone` and `.fail` (15) | -7 | -7 | - |
| the read compare `cmp ax, bp / jne .freefail` becomes `xchg ax, bp` | -3 | -3 | -3 |
| the gate and `COLDCALL .unz` (8), and the trampoline (5; kern_mega `call mod_cs / push ax / mov ax / push ax / retf`, 9) | +13 | +17 | - |
| kern_mega: `mod_cs`, 14 bytes, shared with the arming loop (-10 there) | - | +4 | - |
| `dskw_rbody`'s cut: its high word is 0 (`xor dx, dx` for `mov dx, [dskw_caphi]`) | -2 | -2 | - |
| kern_small: a parity `nop` (below) | - | - | +1 |
| **`.cold`** | **+12** | **+20** | **-2** |

kern_mega's `mod_need` is +8 and `mod_cs` is +14, which makes +20 with
`dskw_rbody`'s -2.

**Parity** (`t_hotpar`, and the speed rule for `lz_lz4`, which a khp1 commit
sped up): kern_big's, kern_emu's and kern_mega's runs after `mod_need` are at
even shifts (+14/+12 and +22/+20). kern_small's -3 would have put `lz_lz4` at
an odd one, so a never-executed `nop` follows `mod_need` there. rdiff reports
"0 identical ones at an ODD shift" in `.cold` on every kernel. kern_mega's
odd count is `.modc` and `.modu`: module code at +81, with no hot routine.

## MEASURED (MartyPC, 4.77 MHz 8088)

One script, base tree and tip tree, each resolving its own kernel's symbols.
Machine: `os8088_xt_vga`, the machine SPEC.md 2.8.7's first measurement used,
an 8088 at 4.772727 MHz. The brief asked for the 5150 profile. On
`os8088_5150_cga`, CGA's full-width Disk window left no bare desktop to drop
the shortcut on, and the window would not move. The CPU and the drive timing
are the same. I booted the 5150 CGA for a look instead (below).

Setup: 360 KB system disk, `apps360.img` as B:.

- **(a)** The first desktop gesture after boot: drag `B:\APPS\CALC.O88` to
  the desktop. That is `MOD_SETS`.
- **(b)** Apple > Control Panel. That is `MOD_CTRL`.

Breakpoints were on `mod_need.sized`, `.check`, `.one` (tip only) and
`.arming`. Each stop recorded MartyPC's cycle counter and its FDC counters
(`reads` is controller read commands, so one per `int 13h` call; `sectors` is
sectors).

CTRL.DRV's PLACEMENT moved on the shipped 360 KB image, which changes what a
read costs:

- base: LBA 332, the 9th sector of a track;
- tip: LBA 342, a track's first sector. os88disk put FORMAT.DRV and DOCK.DRV
  in front of it.

So the tip was measured twice:

- **as shipped**;
- **at the base's LBA 332**: the shipped tip image with FORMAT.DRV, DOCK.DRV
  and CTRL.DRV deleted and re-added in that order, which put CTRL.DRV back at
  cluster 320, LBA 332. `os88disk --verify` passed it.

| | base | tip, same LBA (332) | tip as shipped (342) |
|---|---|---|---|
| (a) gesture, `.sized` -> `.check` | **3 calls, 11 sectors, 804.0 ms** | **3 calls, 11 sectors, 804.3 ms** | 0 calls (the sniff's one-sector peek had cached the track), 40.4 ms |
| (a) `.check` -> `.arming` | 0.1 ms | 0.1 ms | 0.1 ms |
| (a) drop -> "Saved" toast | 8,194 ms | 8,178 ms | 7,390 ms |
| (b) panel, `.sized` -> `.check` (the read) | 4 calls, 38 sectors, 1,624.9 ms | 4 calls, 38 sectors, 1,617.7 ms | 3 calls, 27 sectors, 1,366.8 ms |
| (b) `modc_unz` (`.check` -> `.one`) | - | **221.0 ms** (1,054,720 cycles) | 221.0 ms |
| (b) module in, `.sized` -> `.arming` | **1,625.0 ms** | **1,838.7 ms (+213.7)** | **1,587.9 ms (-37.1)** |
| (b) pick -> window | 7,170 ms, 10 calls / 52 sectors | 7,367 ms | 6,732 ms, 8 calls / 40 sectors |

**The gesture.**

- At the same placement it is the same request: the same calls and sectors.
  The 0.3 ms is 1,400 cycles of rotational phase, not code. The new code on
  this path is about 30 cycles: `inc`/`dec` and the SETS compare.
- As shipped it is faster, but only because of where os88disk put the file.

**The panel open.**

- The decode is 221 ms. That is about 57 cycles a byte for the 15.4 KB the
  decoder writes, the filter included, plus the backward word move of 13.8 KB.
- At the base's placement the 3 fewer sectors buy nothing. The track cache
  reads whole tracks either way: 38 sectors in 4 calls on both. So the open
  is **+214 ms** there, on a ~7.2 s open.
- On the image as shipped it is **-37 ms**, because the read is a call and 11
  sectors shorter.
- Round 1 predicted +10..65 ms. It assumed the 4 fewer sectors would be
  saved, and the track cache takes that saving away.

On kern_mega (a 286 and up, not measured) the decode is the same code, on a
CPU 4-20 times faster.

## LOOKED AT (one boot each, no rows)

- **`os8088_5150_cga` (MartyPC), the tip's 360 KB disk.** `.cold` slid to
  07E5 (from 0870): a mono machine, `mod_cfix` running after `modc_unz`. The
  Control Panel opens on its Scheduler page.
- **kern_mega on QEMU (`build/mega.img`), protected mode** ("Entered
  protected mode"). The panel opens, its Keyboard page draws (`.modu` code),
  and it closes and saves.
  - **The first kern_mega build FAULTED here**:
    `kern_mega FAULT 0D err 0204 at 1094:0C27`. `modc_unz` had taken the
    panel's paragraph from `[dskw_czseg]`, which in protected mode holds the
    claim's SELECTOR (`dskw_hiseg`'s allocator arm). The decoder wrote through
    a scratch selector based on a selector value.
  - The shipped shape is `mega_s2segc` + `mega_oddsegc`, as `dskw_czexp`'s
    `.czlo`. The boot above is that fix.
- The gesture and the panel open on `os8088_xt_vga` were the measurement
  above. Both completed: "Saved" toast, panel window.

## EQUIVALENCE (by reading)

- **`xchg ax, bp` for `cmp ax, bp / jne .freefail`.** Before, a read had to
  answer exactly the capacity, and then `MOD_H_IMG` had to equal it. Now BP
  is what arrived, and `MOD_H_IMG` must equal it, or (settings core only)
  exceed it. A read never answers more than its capacity.
  - Every module row except the two CTRL rows has capacity = the file's
    directory size and `MOD_H_IMG` = the file. A short read is refused by the
    image compare, exactly as it was.
  - A file that changed size under it (disk swap) gives an image that equals
    what arrived, or is refused.
  - The settings core: arrived = min(P, `MODS_SIZE`). P < `MODS_SIZE` is
    refused at `.sized` now, so arrived = `MODS_SIZE`, as before.
  - The ROM door's COPY answers AX = CX = BP, unchanged.
- **The cut for every module read.** `dskw_rbody`'s `.toobig` arm cuts only
  a PLAIN file whose size passes its capacity. Every row's capacity is the
  file size `drv_find` just read from the same entry, except the settings
  core (`MODS_SIZE`, which cut before) and the panel (`MODC_SIZE`, at least
  the two-part file). File I/O is UI-task-only (diskw.inc's banner), so no
  other read runs inside the window.
- **Every `.fail` path after `.sized` is reached before the `inc`**, so it
  has no flag to clear. They are: `MOD_MAX_KB` (`ja .fail`) and the claim's
  `jc .fail`, and from `.sized` itself the floor's `jb .fail` and the
  settings core's new `jb .fail`. The ROM COPY's success path joins `.rdone`,
  which `dec`s.
- **`modc_unz` on a refusal** returns BP = 0, and DI is not the id any more.
  `mod_check` then finds `MOD_H_IMG` > 0 and reads DI against `MOD_SETS`.
  - Unequal: refused.
  - Equal: `.img`, then the arming loop bounds every entry by BP = 0
    (`cmp ax, bp / jae .badarm`). Refused.
  - `mod_cfix` with BP = 0 scans nothing (`sub cx, 4 / jbe .ret`).
- **The backward word move** of an odd S copies one extra byte: the core's
  last byte, read from `MODC_SPLIT - 1`, written to `U - S - 1`. That is
  inside the panel and below the stream, so it is output written before
  anything reads it. `U - S - 1 >= MODC_SPLIT` because R = U - BP >= 1 there:
  BP = U returned earlier, and BP > U cannot arrive.
- **kern_mega's `mega_s2segc` cannot answer 0FFFFh here.** A load claim is
  `mem_claimp_hi_x`'s (`mem_claim_x`, the conventional heap). `mod_hi` lifts
  it above 1MB only after the arming. A re-adopted kept pool pair never reads.

## GATES RUN (at the commit's tree)

- `nice make -j1`: fast tier 59 passed, 0 failed, 1 skipped. `t_pkg` learnt
  the two-part module; it was red until it did.
- `nice make -j1 small`, `mega` (megaseg 3,368 of 3,382), `emu`, and
  `budget-check`: all four budgets met.
- `tools/stkbalance.py` over `mod.inc`, `ctrl.inc` and `diskw.inc`: the same
  8 findings as the base (KENT-ladder exits seen one file at a time).
- `python3 tools/os88ovlchk.py`: clean.
- `t_kernmods` (62 checks) and `t_moddrop` (35): clean.
- `python3 tools/checkdocs.py`.

## REFUSED

- **Word move on kern_mega** (-13 ms on the XT; kern_mega is a 286). It costs
  7 core bytes, which put kern_mega's settings core at 3,589 against 3,584, so
  every gesture there reads an eighth sector.
- **`[dskw_czseg]` for kern_mega's panel paragraph** (-4 core bytes). It is the
  selector in protected mode, and it faulted (above).
- **`modc_unz` for the settings core too** (gate on AL, not DI). This was the
  first build: 4 resident bytes less, because the short-core refusal lived in
  `modc_unz`. It puts 11 more bytes in the core, which takes kern_mega's over
  seven sectors.
- **`call COLD_SEG:.unz`.** `os88cfx` refuses `.cold` naming its own segment
  (SPEC.md 2.10.2). Bare `push cs` is refused by `os88ovlchk`.
  `COLDCALL` is the sanctioned spelling.
- **The read at offset R** (`U - P`), so the stream needs no move. The core
  then lands at R, where it cannot run. Moving it back is resident code: about
  +20 bytes for about 27 ms.
- **The panel as a SEPARATE file** (a plain CTRL.DRV core and a packed panel
  file through the existing transparent read). It might be nearly free
  resident: the cut machinery would go. But it is a second file on every
  disk and in the installer's inventory, and not the shape the owner priced.
  It goes to DEFERRED for its numbers.

## DEFERRED (estimates, labelled)

- **The split as a separate file**, est. -40..+10 resident. Removing the cut
  machinery saves about 35 bytes; the second name and read add about 30. A
  1 KB-cluster disk loses back the cluster the split saves. That is WANTS
  THE OWNER if anybody wants it.
- **Decode speed.** The 221 ms is mostly the decode (about 57 cycles a byte)
  and the E8 filter's inverse pass. The filter is worth 500 bytes (1 sector)
  here, so dropping it would buy about 45 ms for 500 disk bytes.
- **kern_mega's core has 2 bytes left under seven sectors** (3,582 of
  3,584). The next settings-core byte on kern_mega costs every gesture there
  a sector, unless `modc_unz`'s mega arm gives some back.

## WANTS THE OWNER

- **The panel open's cost on the XT.** +214 ms when CTRL.DRV keeps its old
  place on the 360 KB disk; -37 ms where os88disk now puts it. That is the
  decode (221 ms) against what the shorter file saves, and the track cache
  makes the second depend on placement. The gesture is unchanged. Taken,
  because the owner priced resident bytes; said here because round 1's
  "+10..65 ms" prediction was low.

## WANTS AN ABI BREAK

None. The module header, the CZ container and the directory hint are
unchanged. The two-part file is the kernel's own file of its own build.

## CROSS-FILE

- `kernel/diskw.inc` `dskw_rbody` (k-disk's file; the brief gave this
  routine to m-ctrl2): the cut's high word, -2.
- `kernel/mod.inc` `mod_need` / `mod_check` (k-core's file; given to
  m-ctrl2), and the new `mod_cs`.
- `tests/unit/t_pkg.py`: two-part modules are checked as their image.
- `tools/os88drv.py`: `mod_two_part`, inside `image_unwrap`.
- Nothing in r2-big's or r2-move's files.

## ROWS TO RUN (named, not run - the one measurement above aside)

| what changed | rows |
|---|---|
| the panel's load (`mod_need` `MOD_CTRL`, `modc_unz`) | `cpup`, `cpnames`, `cpnameshdd`, `btncp`, `cplistrow`, `cppromise`, `cpwide`, `wall`, `vesacp`, `vesatick`, `modcache` (which runs `tests/modkeep.py`, whose host leg reads images through `image_unwrap`) |
| the settings core (`MOD_SETS`: the short-core refusal, the cut) | `desksc`, `kbdsettings`, `kbdsettings-small`, `kbdlayouts` |
| every module read (`[dskw_trunc]` round every read, the `xchg`) | `modcache`, `regrowshed`, `romnodisk`, `romsmall` (kern_big's ROM copy is a whole image, which `modc_unz` leaves alone), `small128` |
| kern_mega | `megamodcache`, and `tests/megaport.txt`'s `cpup`/`vesacp`/`desksc` entries; `megamod` and `lzmod` as the brief named them (both are about MOD music files and BEVERLY.MOD, not kernel modules) |
| kern_small's `mod_need` (-3 and a parity `nop`) | `small128`, `kbdsettings-small` |

## DEFECTS FOUND

- **None at the base.**
- **One in this work, fixed before the commit**: kern_mega's protected-mode
  fault (LOOKED AT, above).
- **No row covers kern_mega's module loads with the panel's pages.** The QEMU
  look is the only kern_mega evidence here. `megaport`'s `cpup` entry should
  be in the coordinator's union.
