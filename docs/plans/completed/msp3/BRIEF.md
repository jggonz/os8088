# kern_mega size pass 3: the brief every agent reads first

Branch `claude/mega-size-pass-ncei1j`, cut from `elendilon` at `33356f648`
on 2026-12-05. This is kern_mega's **third** size pass: pass 1's record is
`docs/plans/completed/msp1/`, pass 2's is `docs/plans/completed/msp2/`
(`SUMMARY.md` is its coordinator's record). The kern_big passes since then
are `ksp21` (`HANDOFF-KERNEL-SIZE-P22.md`) and `ksp23`. Each agent works in a
git worktree of its own at `/home/user/wt/<name>`, on a branch `msp3-<name>`
cut from the commit that adds this file, and writes its record to
`docs/plans/completed/msp3/<name>.md`. The coordinator merges the branches.
**Agents do not push.**

## 0. The brief

The owner's words: *"Run a comprehensive kernel size pass on kern mega. I
have extra capacity, so you can use agents and go deep. The target is NOT
just conventional ram; on mega, ram is ram; so dig into all components.
There is no exact target this time, just as much as can be obtained; even
small wins add up in the end. Things that don't belong solely to mega are in
scope; wins on big/small are accepted and in scope when noticed. This time
will not be an ABI-breaking run."*

So, and this is the difference from passes 1 and 2:

* **A byte of RAM is a byte of RAM, wherever kern_mega keeps it.** Passes 1
  and 2 weighted a conventional byte above an above-1MB one. This pass does
  NOT: `.text`, `.bss`, `.lowbss`, `.vgabuf`, `.cold`, `.mega` and its
  scratch all count the same. **Moving a byte from one section to another is
  therefore NOT a saving** (it can still matter to a budget or the 64KB
  window - say so - but it is not this pass's product). Making it smaller is.
* **The module images are RAM too.** CTRL, CPWIDE, DISKOPS, HIBER, STIKMENU,
  WALL, DESK, FSCHECK, KEYBOARD, FORMAT, EXTD, DOCK, WIN95 and SERIAL are
  heap claims while they are loaded (image + its `b` section). A byte off an
  image is a byte saved, and a disk byte saved besides. Quote the UNPACKED
  image (`os88drv.image_unwrap`) and the packed file both.
* **Boot-time transients count, a little less**: `.boot2`, `.boot3` and
  `.ovl` are given back, but `KERN_SIZE` at boot is what a machine must hold
  to boot. Report them; take them when they come free.
* **No byte goal.** Everything you can obtain, small wins included: a 1-byte
  item that is safe is taken.
* **Shared code is in scope**: a change in code kern_big, kern_small or
  kern_emu also assemble is welcome, and it is measured on every kernel it
  reaches. **No kernel may grow, net.**
* **THE ABI IS FROZEN** (section 1).

Read before writing any code, in this order:

1. this file;
2. **pass 2's note for your area** (`docs/plans/completed/msp2/<area>.md`)
   and pass 1's (`msp1/`) - their DEFERRED, REFUSED, WANTS THE OWNER and
   CROSS-FILE lists. **Pass 2's DEFERRED lists are where this pass starts**.
   A REFUSED item is not re-proposed unless its reason no longer holds -
   and "a conventional byte is worth more" WAS a reason in passes 1-2 that
   no longer holds: an item refused only because it moved bytes above 1MB
   or traded conventional for `.mega` is worth re-reading against section 0.
   Say in the note what changed;
3. `docs/plans/completed/msp2/BRIEF.md` sections 1-3 (rules, method, note)
   and `docs/plans/completed/ksp14/BRIEF.md` sections 2-4 (method,
   environment, note) - **this brief wins where they differ**;
4. **`docs/plans/completed/ksp18/BRIEF.md` section 1, THE SPEED RULE**, word
   for word;
5. `docs/plans/completed/HANDOFF-KERNEL-SIZE-P22.md` sections 3, 5 and 7, and
   `docs/plans/completed/ksp21/<file owner>.md` / `ksp23/*.md` for any
   shared file you touch (REFUSED lists);
6. `docs/plans/KERN-MEGA-PLAN.md` (head and the section-14 parts that name
   your code), `docs/plans/completed/KERN-MEGA-SEGMENTS-PLAN.md` (what
   `.mega` is, who may name it), `KERN-MEGA-MEMORY-PLAN.md` if you own memory
   code, `docs/plans/KERNEL-BYTE-QUEUE.md` and `docs/plans/LAST-DROP-BYTES.md`
   for items in your files;
7. CLAUDE.md's Hard rules and its banner: **bytes, not rungs**.

### 0.1 The base, assembled (`33356f648`)

Section lengths off each kernel's map (`/tmp/msp3/secs.py <map>`), and
`tools/kernsize.py --build build/megak --json` (saved as
`/tmp/msp3/base-mega.json`; `base-big.json` is kern_big's; `base-secs.txt`
has all four).

| kernel | `.text` | `.bss` | `.cold` | `.lowbss` | `.vgabuf` | `.vga` | `.mega` (+scratch) | resident |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **kern_mega** | 45,219 | 5,217 | 52,576 | 5,602 | 336 | - | 24,848 (+1,510) | **133,798** (+1,510) |
| kern_big | 39,557 | 4,990 | 37,376 | 5,358 | 336 | 2,197 | - | 89,814 |
| kern_emu | 39,730 | 4,958 | 37,240 | 5,358 | 336 | 2,197 | - | 89,819 |
| kern_small | 28,871 | 2,797 | 20,477 | 2,868 | 0 | - | - | 55,013 |

kern_mega's boot sections: `.boot2` 3,156 (kernsize; 3,354 in the map with
its pad), `.boot3` 6,689 (`.boot3m` 449 of it), `.ovl` 3,274; `KERN_SIZE`
141,312 at boot; footprint after the switch 61,952 of `KERN_BUDGET` 68,096;
`.text`+`.bss` window 50,436 of 65,536; `tests/megaseg.txt` allows 3,763
against a measured 3,692.

**kern_mega's module images** (unpacked image, then its scratch section):

| module | section | image | scratch | packed file |
|---|---|---:|---:|---:|
| CPWIDE.DRV | `.modv` | 31,718 | 874 | 19,251 |
| CTRL.DRV | `.modc` + `.modu` | 3,554 + 15,271 | 258 | 18,825 |
| DISKOPS.DRV | `.modl` | 12,107 | - | 10,025 |
| HIBER.DRV | `.modh` | 11,632 | 608 | 9,343 |
| STIKMENU.DRV | `.modn` | 8,390 | - | 3,722 |
| WALL.DRV | `.modg` | 8,047 | 5,519 | 2,395 |
| FSCHECK.DRV | `.modfs` | 6,239 | - | 5,237 |
| DESK.DRV | `.modj` | 4,719 | - | 4,197 |
| KEYBOARD.DRV | `.modq` | 3,943 | 16 | 2,534 |
| FORMAT.DRV | `.modf` | 3,470 | - | 3,044 |
| EXTD.DRV | `.modx` | 2,622 | - | 2,413 |
| DOCK.DRV | `.modk` | 2,303 | - | 2,063 |
| WIN95.DRV | `.modw` | 1,640 | 126 | 1,358 |
| SERIAL.DRV | `.mods` | 1,152 | - | 991 |

**Where kern_mega's bytes are beyond kern_big's** (`python3
tools/os88megaseg.py`, which every agent should run at its base):
`.text` +5,662 (vga12.inc +1,700 - kern_mega keeps `.vga` in `.text` -,
mega.inc +1,442, `?macro` +844, fsx.inc +351, mouse.inc +267, megados.inc
+194, wm.inc +186, kernel.asm +129, icons.inc +118, viddet.inc +108);
`.bss` +227 (diskw +44, filecp +40, `?macro` +39, disk +29, instance +24,
driver +24); **`.cold` +15,200** (mega.inc +5,067, **diskw.inc +2,454,
disk.inc +2,400, memory.inc +1,736**, `?macro` +641, driver.inc +627,
fsx.inc +443, filecp.inc +286, desksc.inc +254, files.inc +226, loader.inc
+214, mod.inc +202, lz.inc +175); `.mega` 24,848 (mega.inc 16,209, **fsx.inc
4,800**, megados.inc 2,887, os88la.inc 404, `?macro` 302, snd.inc 125,
os88ub.inc 121). Since `ksp23` (`880713646`) the shared tree is unsized:
`tools/os88rdiff.py kernel 880713646 33356f648 -D KERN_MEGA` reads `.text`
+242, `.bss` +31, the modules +770 (the MCGA work, the CPWIDE strings, the
light pen's follow-ups).

## 1. The rules this pass

* **No kernel grows, net, and no item is taken unless it is net smaller** on
  every kernel it reaches, counting resident sections and the module images
  that kernel loads. An item that grows a module to shrink a resident
  section (or the reverse) is taken only when the sum is smaller, and the
  note says both halves. A section MOVE is zero, not a saving (section 0).
* **THE ABI IS FROZEN.** `tools/abi.lock.json` does not change. Neither do
  `apps/os88api.inc`, `drivers/os88drv.inc`, `apps/os88mega.inc`, the C SDK
  (`apps/cc/`), any `OSAPI_*` slot's register contract, any record or
  structure layout a package or driver reads (SPEC.md 20), a module's or
  driver's header, a published module entry's order, or a file format
  (hibernate images are kernel-internal: a format change there is allowed
  and says so). A saving that needs any of those is **WANTS AN ABI BREAK**:
  write it in the note with its bytes, and do not build it. Fold nothing
  into `docs/plans/ABI-BREAK-LIST.md`; the coordinator does.
* **Shared include files under `apps/`** (`os88ui.inc`, `os88la.inc`,
  `os88ub.inc`, ...) are part of the SDK when a package includes them: a
  change there rebuilds every such package, may not change what a package
  sees, and the packages' total counts in the sum.
* **Functionality**: byte-identical behaviour, refusal paths included. A
  message reworded or dropped, a feature that needs the system disk where it
  did not, a limit lowered, or a kern_mega diagnostic removed from a shipped
  build is WANTS THE OWNER, with its bytes. E9 output on the shipped
  kern_mega is already gone (msp1/e9gate.md): check `MEGA_E9` / `MEGA_DIAG`
  / `MEGA_TRAPLOG` before assuming a string or a routine ships. Knob-only
  code (`MEGADIAG=1`, `MEGATRAP=1`, ...) is not a target, but every knob
  build that assembles at the base must still assemble (`soak -k
  buildmatrix` is the coordinator's; check the knobs your file names with
  `make BUILD=/tmp/msp3/<name>/k KERN_MEGA=1 MEGADIAG=1` or the like).
* **Speed**: ksp18 BRIEF section 1, word for word. kern_mega's hot paths
  are the reflection (`mega_svc*`), the IRQ halves (`mega_t08`, `mega_k09`,
  `mega_i16`), the package call (`MEGA_PCALL`, `wm_pkgcall`, `sch_rhook`),
  `mega_lincopy`/`mx_*copy`, the native floppy's transfer and every khp1 /
  kern_big hot routine kern_mega also assembles (`tests/hotpar.txt`).
  Cycle-neutral or faster there, with the count in the note. **No change
  adds an `int 13h` call or a reflected interrupt to any operation.**
* **The 286 reset path** runs on neither QEMU nor Bochs. Prove equivalence
  by reading and NAME the 86Box check (docs/86BOX.md, `vm/286-*`); the
  coordinator runs those once after the merge.
* **Do not bless** `tools/kernsize.py`'s baseline, and **do not edit
  `tests/megaseg.txt`** unless your change raises the figure past its
  allowance (it should not). The coordinator sets it from the gate's reading
  after the merge (pass 21's lesson: branches' deltas do not add).

## 2. The fourteen agents and what each owns

Ownership is by FILE (and by line range in `mega.inc`, at the base: a hunk
that straddles a boundary belongs to the lower range). **A module section's
hunks (`section .modX`) belong to that module's agent, whatever file they
sit in.** A file in no row is free to whoever reaches it first: say so in
your note's TAKEN line. Anything you see in another agent's files goes in
your note's *CROSS-FILE* with its bytes; you do not edit it.

| agent | owns | start from |
|---|---|---|
| **pmsw** | `mega.inc` **1-3062**: state, the switch in and out (`mega_enter*`, the 286 reset landing, the 386 CR0 path), GDT/LDT/IDT build, the IRQ halves and the field notes in that range | msp2/pmcore.md DEFERRED (`mega_capon .pair`, `mega_tell`), msp2/bootonce.md DEFERRED 2 (`mega_bgdt`), msp2/megados.md DEFERRED 6 |
| **pmsvc** | `mega.inc` **3063-7160**: reflection (`mega_svc*`), the fault reporter and #GP fixups (`mega_gpfix`, `mega_gpw`), `mega_k09`/`mega_i16`, the API cells' kern_mega stubs, the hex/string helpers, the huge-claim code | msp2/pmcore.md DEFERRED (`mega_report` table ~-12, `mega_svc` front half ~-20, the prefix walkers ~-40, `mega_dsimg`/`mega_csdata`), msp2/pmcore WANTS THE OWNER 4 (`mega_k09`'s ladders as a table, ~-22: hot, so only at a count) |
| **pmfd** | `mega.inc` **7161-9198**: the native floppy (`mega_fd*`, the 765/8237 path, its fallbacks) | msp2/pmfd.md DEFERRED (single-caller routines at the call, `mm_fdrprobe`, the E9 tables) |
| **pmmem** | `mega.inc` **9199-12951**: memory above 1MB - the pool, `mx_tab`, `mega_lincopy`, the LDT allocator, selectors | msp2/pmmem.md DEFERRED 1 (`mx_next`, ~-40), 2 (`MXT_ES` held, ~-30), 4 (`pusha`/`popa`, ~-70, read the stack), 5, 7 |
| **pmclaim** | `mega.inc` **12952-end**: claims and regrow, module/region ownership, the `.mega` bodies low code calls, the video and VESA arms at the file's end | msp2/pmmem.md and msp2/pmfd.md items in this range (`mega_hugef` flags, the claim paths); the largest `.mega` routines here first |
| **megados** | `megados.inc`, `megapark.inc`, `megares.inc` | msp2/megados.md DEFERRED 1-6 |
| **shdisk** | every routine in `disk.inc`, `drvvol.inc`, `lz.inc`, `lzfilt.inc`, `clu.inc`, and `fsck.inc` outside `.modfs` | **disk.inc's kern_mega `.cold` is +2,400 over kern_big** - find what it is (FAT32? CLU_*? KSEG?) and whether all of it is needed; then the shared routines |
| **shdiskw** | `diskw.inc` (outside `.modf`), `diskmut.inc` (outside `.modl`), `loader.inc`, `files.inc`, `filecp.inc` (outside `.modp`), `fdlg.inc` (outside `.modd`), `assoc.inc`, `dskwin.inc` | **diskw.inc's kern_mega `.cold` is +2,454 over kern_big**, `.bss` +44; filecp +286 `.cold` +40 `.bss`; loader +214 |
| **shmem** | `memory.inc`, `mod.inc`, `instance.inc`, `sched.inc`, `events.inc`, `clip.inc`, `apps.inc`, `driver.inc` (outside the module sections), `xmem.inc`, `xmabi.inc`, `desksc.inc` (outside `.modc`), `keyboard.inc` (outside `.modq`), `kernel.asm` (bar kmain's order, which is bootonce's), `clock.inc`, `clockw.inc`, `cpudet.inc`, the knob-only `kbddiag.inc`/`moudiag.inc`/`stkdiag.inc`, and `.lowbss` as a whole (what it is on kern_mega, +244 over kern_big) | memory.inc's kern_mega `.cold` +1,736 (msp2/shared.md DEFERRED 1 `mem_ispm` ~-40, 2), driver.inc +627 (DEFERRED 3 `drv_fs_hi`), mod.inc +202, the `?macro` growth (+844 `.text`, +641 `.cold`: which macros grow on kern_mega, and why), DEFERRED 5 (`MEGA_PCALL`) |
| **shvid** | `fsx.inc` (all of it, **including its 4,800 bytes of `.mega`**), `vga12.inc`, `softgfx.inc`, `mouse.inc`, `mouproto.inc`, `icons.inc`, `viddet.inc`, `vidsel.inc` (outside `.modu`), `vidext.inc`, `vxabi.inc`, `snd.inc`, `font.inc`, `wm.inc` (outside `.modu`), `menu.inc`, `ui.inc`, `fprog.inc`, `toast.inc`, `blank.inc`, `band.inc`, `spinner.inc`, `splash.inc`, `vmmouse.inc`, `vmmabi.inc`, and the kernel's use of `apps/os88la.inc` / `os88ub.inc` / `os88ui.inc` | fsx.inc's `.mega` (never sized as a whole), the `.text` kern_mega arms of vga12/mouse/fsx/icons/viddet, msp2/shared.md DEFERRED 7 (`font_rn_*`, hot) |
| **bootonce** | `boot3.inc`, `bootprof.inc`, `boot/`, and the code that runs ONCE: `.boot2`, `.boot3`, `.ovl`, kmain's order, and the boot-once protected-mode code wherever it lives (`kmain_hic` and its four far calls - `drv_hiboot_f`, `mem_hicaches_f`, `stik_boot`, `as_bootc` -, `mega_layoutf`, `mega_coldupf`, `mega_tset`, `mega_rung`, the gate's halves). **These routines are bootonce's to change or move; their owners by file leave them alone** | msp2/bootonce.md DEFERRED 2-6 and its REFUSED init tail: **with "ram is ram", ~660 bytes of boot-once `.cold` above 1MB is now worth a mechanism** - an init tail dropped after the switch, or the code moved into the blob. Price it, build it if it pays |
| **modcpw** | CPWIDE.DRV: `cpwide.inc`, `cpw_drv.inc`, `cpw_thm.inc`, `cpw_vid.inc`, `cpw_wal.inc`, `cpwkit.inc`, `cpwfmt.inc` (`.modv`, 31,718 + 874) | the largest module image; never size-passed as a whole. Strings, tables, repeated widget setup |
| **modctrl** | CTRL.DRV (`ctrl.inc` and every `.modc`/`.modu` hunk: driver.inc, desksc.inc, desk.inc, dock.inc, fdlg.inc, shutdown.inc, vidsel.inc, wm.inc), KEYBOARD.DRV (`.modq`: keyboard.inc's module half, `keyfont.inc`, `keyfont-data.inc`, `keymaps.inc`), `cpwlay.inc` and `pc1video.inc` (included by ctrl.inc), SERIAL.DRV (`serial.inc`), WIN95.DRV (`winmod.inc`), EXTD.DRV (`extmod.inc`), DOCK.DRV (`dockmod.inc`) | CTRL.DRV is 18.8KB; msp2/shared.md DEFERRED 4 (KSEG in `.modc`, ~-15) |
| **moddisk** | DISKOPS.DRV (`diskops.inc`, `compress.inc`, the `.modl` hunks), FORMAT.DRV (`ascw.inc`, diskw.inc's `.modf`), FSCHECK.DRV (`fsck.inc`'s `.modfs`), HIBER.DRV (`hiber.inc`, `hbstub.inc`, `hbstage.inc`, `hbmark.inc`, `.modh` hunks), STIKMENU.DRV (`stikmenu.inc`), WALL.DRV (`wallmod.inc`), DESK.DRV (`deskmod.inc`), and kern_small's FILECP.DRV/FDLG.DRV (`.modp`/`.modd`) | msp2/modcsdo.md DEFERRED 1 (the remaining far calls by register reordering, ~-200) and 3 (~-20); msp2/megados.md DEFERRED 1 (`mega_hbxl`.. 22 bytes); WALL.DRV's 5,519 of scratch |

Other opportunities seen in your own code are yours (a neighbour, a routine
your code calls). kern_big-only code in a file you own is in scope - measure
it on every kernel it reaches and keep kern_small and kern_emu building.

## 2.1 The shapes that paid before

In passes 16-21 and msp1-2 most bytes came from: single-caller routines
written in at the call; callee-saves no caller reads; shared tails; flags
and constants loaded twice; `mov reg, imm` that `xor`/`cbw`/`cwd` already
gives; strings and tables duplicated across a module and the kernel; data
that a register already holds; DS/ES loads repeated per site (CSDO/KSEG on
kern_mega); zero-initialised data in a progbits section; and on kern_mega,
code assembled into BOTH a `.text` arm and a `.mega` arm that only one path
can reach. **Read every routine in your files**, the hot ones for setup and
tails, the cold ones for everything.

## 3. Method

* **First command**: `cd /home/user/wt/<name> && git status` - you are on
  `msp3-<name>`; if you are not, stop and say so. **Never edit or build in
  `/home/user/os8088`**: it is the coordinator's tree.
* **Scratch**: `/tmp/msp3/<name>/` (yours alone). **Never `git stash`**: it
  is one stack for every worktree. `git show <base>:path`, `os88rdiff`, or a
  private `git worktree add` of the base are the safe ways to compare.
* **Your worktree's `build/` is pre-seeded** with a complete build of the
  base (kern_big in `build/`, kern_mega in `build/megak/`, kern_small in
  `build/smallk/`, kern_emu in `build/emuk/`), every tracked file dated
  older, so your first `make` rebuilds only what the build number and your
  edits reach. If `make` starts rebuilding every package, stop and say so.
* **Fourteen agents share 4 cores and 15 GB.** Iterate with
  `tools/os88rdiff.py kernel 33356f648 . -D KERN_MEGA` (per routine, every
  section including the module images; add `-D KERN_SMALL` / `-D KERN_EMU`
  / nothing for the others) and `python3 tools/kernsize.py --json` - each
  assembles in seconds. Run full builds as `nice make -j1 ...`, **one at a
  time in your tree**, only to gate a commit.
* **Measure base and tip yourself**, ASSEMBLED, never estimated:
  `/tmp/msp3/secs.py build/megak/kernel.map` (and `build/kernel.map`,
  `build/smallk/kernel.map`, `build/emuk/kernel.map`) after the builds;
  module images by `os88drv.image_unwrap` (snippet: `/tmp/msp3/mods.py
  build/megak`). Say whether a saving fell into a pad.
* **Commits**: small batches, messages ending `(kern_mega size pass 3)`
  and then these two trailer lines, exactly:

      Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
      Claude-Session: https://claude.ai/code/session_01Wo8a4pdQPGrtD8Ynj9JjdU

  Never put a model name anywhere else. Gate each commit: `nice make -j1
  mega` and `nice make -j1` (the fast tier), plus `nice make -j1 small` /
  `emu` if you touched code they assemble; `python3 tools/os88ovlchk.py` if
  you moved code between sections; `tools/stkbalance.py` over touched files
  (base against tip: no new unbalanced path); `python3 tools/checkdocs.py`
  after `git add`. SPEC.md moves with any kernel-internal contract you
  change, in the same commit.
* **Equivalence**: where no row reaches a path, prove it - a unicorn
  harness against the base kernel's own bytes, a model, or a careful
  reading recorded in the note. "It assembled" is not equivalence. A
  reference walk misses fall-through entries: verify every moved entry by
  READING.
* **Rows: agents run NO rows.** No soak row, no `test-full`, no row script
  by hand, no scratch emulator script that measures what a row measures
  (CLAUDE.md's Testing section: the coordinator runs the deduplicated union
  of every note's named rows ONCE after the last merge). **NAME the rows**
  covering each change: `mega*` in `tests/suite.py`, `mega-*` in
  `tests/megaport.txt`, `box-*` in `tests/box86port.txt`, and for a shared
  change the rows about what you touched (grep `tests/suite.py`). A number
  that DECIDES a design is taken once by you and written in the note.
* **Leave no process behind**: no emulator should be needed; if you start
  one, stop it.

## 4. The note

`docs/plans/completed/msp3/<name>.md`, pass 2's shape:

* **BASE AND TIP**: kern_mega every section, the resident total, the module
  images you touched, `KERN_SIZE` and the footprint; kern_big, kern_small and
  kern_emu byte-identical (same build number: `kernsize --json` /
  `secs.py` and `os88rdiff`) or their delta.
* **TAKEN**: per item, bytes per section per kernel, cycles if hot, and the
  int 13h count if on a disk path.
* **REFUSED** (with the arithmetic), **DEFERRED** (estimated bytes,
  labelled - pass 4's work list; be generous), **WANTS THE OWNER**,
  **WANTS AN ABI BREAK** (what changes, who it breaks, est. bytes),
  **CROSS-FILE** (owner, bytes), **ROWS TO RUN** (named, not run),
  **DEFECTS FOUND**.

After adding the note, `git add` it, run `python3 tools/os88index.py`, and
commit both (`tools/os88index.py` counts tracked files only).

**Your final message to the coordinator is ONE message**: branch tip, the
kern_mega delta per section and the resident total, module image deltas,
other kernels' deltas, WANTS THE OWNER and WANTS AN ABI BREAK (one line
each), the rows to run, defects found, and anything that blocked you.
