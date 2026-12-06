# Size pass vsp1: the brief every agent reads first

Branch `claude/mcga-vesa-completeness-plan-b68ijm` (the VESA/MCGA
completeness work, `docs/plans/VIDEO-COMPLETE-PLAN.md`), with `elendilon`
merged in at `5a9028e81` - which brought kern_mega size pass 3 (`msp3`) and
the CPWIDE speed and size round. Each agent works in a git worktree of its
own at `/home/user/vc/<name>`, on a branch `vsp1-<name>` cut from the
commit that adds this file, and writes its record to
`docs/plans/completed/vsp1/<name>.md`. The coordinator merges the branches.
**Agents do not push.**

## 0. The brief

The owner's words: *"Lets run a size pass to try to recover the newly used
resident space - given this pass mostly benefits VESA, and it costs
non-VESA. Also a size pass on the modules, with a focus on ctrl's disk. And
a pass on the packages with a focus on disk also. The size passes can first
look at added code, but then also pass anything else outside to offset
space - so this is a general size pass of a very large scope."*

So there are three passes in one, and each agent is in exactly one:

* **RESIDENT** (the `k-*` agents). The VESA/MCGA work added resident bytes
  to every machine, VESA or not: on kern_big `.text` +213, `.bss` +15,
  `.cold` +34, `.vga` +16 (one 512-byte step of `KERN_SIZE`, 95,232 to
  95,744); on kern_mega `.text` +241, `.bss` +15, `.cold` +57, `.mega`
  +8, and **`tests/megaseg.txt` is 12 bytes OVER at the base** (3,394
  against 3,382: `fsx.inc` +10, `toast.inc` +2). The goal is to give that
  back and more: first out of the added code itself, then out of anything
  else in your files. kern_small did not grow and must not.
* **MODULES** (the `m-*` agents and `d-*` for drivers). A module image is a
  heap claim while loaded and a file on the system disk always. **Disk
  bytes are this pass's first measure for modules, CTRL.DRV above all**:
  quote the PACKED file and the unpacked image both (`mods.py`). The work
  added, packed: VESA +408, CTRL +363, WALL +146, HIBER +126, EXTD +95,
  CPWIDE +66; on kern_mega CTRL +594 and a 5,099-byte VESA.DRV of its own.
  **CTRL.DRV ships UNPACKED at the base (image 18,820 = file 18,820) while
  every other module is lz4-packed** - why, and what it would take to pack
  it, is `m-ctrl`'s first question.
* **PACKAGES** (the `p-*` agents). **Disk bytes first**: the packed
  `.o88` (`pkgs.py`), and the clusters on the disks that are tight -
  `apps.img` has 3 of 2,847 free, `apps120.img` 12, `setup-360.img` 10,
  `small360.img` 10, `os8088-360.img` 26 (`disks.py`; base figures in
  `/home/user/vc-logs/vsp1/base-*.txt`). The work added, packed: Video
  +1,383, Arcade +864, WIN16 +608, Browser +575, 1942 +208, PiXEL +144,
  RealDMG +144, Desk Clock +135, Tracker +121, REDLINE +97, Install +92. A
  package's unpacked image and bss matter too (a heap claim), second.

In all three: **added code first, then everything else in your files** -
no byte goal, every safe byte taken, small wins included. The lists of what
the VESA/MCGA work added, per routine, are
`/home/user/vc-logs/rdiff-big.txt` and `rdiff-mega.txt` (kernel and
modules, old base `33356f648` to the pre-merge head) and, for a package,
`python3 tools/os88rdiff.py apps/<pkg>/<pkg>.asm 33356f648 .`.

Read before writing any code, in this order:

1. this file;
2. **`docs/plans/completed/msp3/BRIEF.md` sections 1 (rules), 2.1 (the
   shapes that paid), 3 (method) and 4 (the note)** - they bind here as
   written, with this file winning where they differ (names, paths, the
   trailer, the base). Its section 0's "a byte of RAM is a byte of RAM" holds
   on kern_mega; on kern_big and kern_small a section move is likewise not a
   saving, except that moving code OUT of resident sections into an
   on-demand module the feature already requires IS one (CLAUDE.md, *Hard
   rules*: is the feature a module?) - say both halves;
3. **`docs/plans/completed/ksp18/BRIEF.md` section 1, THE SPEED RULE**, word
   for word; PERFORMANCE.md Part 5 if your path is in its table;
4. the notes of the passes that last swept your files - their DEFERRED,
   REFUSED, WANTS THE OWNER lists are where you start after the added code:
   `docs/plans/completed/msp3/<area>.md` (yesterday: modctrl, modcpw,
   moddisk, shvid, shmem, shdisk, shdiskw, bootonce...), `ksp23/`, `ksp21/`,
   `HANDOFF-KERNEL-SIZE-P22.md`, `HANDOFF-APPS-SIZE-P2.md` (packages),
   `docs/plans/KERNEL-BYTE-QUEUE.md`, `docs/plans/LAST-DROP-BYTES.md`. A
   REFUSED item is not re-proposed unless its reason no longer holds;
5. `docs/plans/VIDEO-COMPLETE-PLAN.md` section 6 and the SPEC sections of
   the added code you own (SPEC.md 120.11-120.27 VESA, 39.35.1-.8 MCGA) -
   the behaviour you must keep;
6. CLAUDE.md's Hard rules and its banner: **bytes, not rungs**.

### 0.1 The base, assembled (`5a9028e81`)

```
kernel         text     bss    cold     vga  lowbss  vgabuf     ovl   boot2   boot3   ksize    mres
kern_big      39946    5006   37396    2213    5358     336    2101    3271    8448   95744       -
kern_small    28955    2798   20464       0    2868       0    1484    3004    2400   56832       -
kern_emu could not measure
kern_mega     45330    5229   50198       0    5602     336    3270    3163    6705  135680   61952
```

(`mres` is kern_mega's conventional footprint after the switch. kern_emu
tracks kern_big.) Module images and packed files: `base-mods.txt`; packages:
`base-pkgs.txt`; disks: `base-disks.txt` - all in
`/home/user/vc-logs/vsp1/`, with the scripts that made them (`secs.py`,
`mods.py`, `pkgs.py`, `disks.py`: run from your worktree's root).

## 1. The rules this pass (beyond msp3's section 1)

* **No kernel grows, net; no module image, no packed module, no packed
  package and no disk's cluster count grows, net.** An item is taken only
  when it is net smaller on everything it reaches. For a `p-*` or `m-*`
  item the PACKED size is the judge: an unpacked saving that packs larger
  is refused (lz4 does that - measure, never assume).
* **THE ABI IS FROZEN**, as in msp3: `tools/abi.lock.json`,
  `apps/os88api.inc`, `drivers/os88drv.inc`, `apps/os88mega.inc`, the C
  SDK, `kernel/vxabi.inc`'s verbs and selectors as VESA.DRV and the kernel
  share them (kernel-internal: may change, both sides in one commit, said in
  the note), file formats. A saving that needs a break is **WANTS AN ABI
  BREAK** in the note, not built.
* **Functionality is byte-for-byte the user's**: every mode, card, refusal
  message, adapter and kern_mega path the VESA/MCGA work delivered stays.
  Dropping a feature, a card's bank path, a message or a mode to save bytes
  is WANTS THE OWNER with its bytes - not taken.
* **Shared includes under `apps/`** (`os88ui.inc`, `os88api.inc`'s macros
  such as `OS88_PREFER_GROW`, ...) belong to `p-sdk` alone; a change there
  is measured as the SUM over every package that includes it.
* **A package's art and data are in scope when the change is lossless and
  deterministic**: a better host-side encoding the package decodes for no
  more code than it saves (measure packed), duplicate assets, tables a
  routine can compute. Never a lossy change, never a fetched or generated
  input, and `apps/arcade/prebuilt/` is refreshed only by its own target.
* **megaseg**: `make mega` ends in `os88megaseg`'s check, which is RED at
  the base by 12 bytes. Everything is built before it. A reading of 3,394 or
  less is the base's and not yours; yours must not be higher. Clearing it is
  `k-vid`'s first item. Do not edit `tests/megaseg.txt`; do not bless
  kernsize.
* **Commits** end `(size pass vsp1)` and then exactly:

      Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>
      Claude-Session: https://claude.ai/code/session_01Wo8a4paVktvTLtW47rtJ6x

  whatever your own harness suggests. Never a model name anywhere else.
* **Rows: agents run NO rows** (msp3 section 3). Name them in the note. A
  boot to LOOK is allowed where a change is visible (one, screenshots
  cropped); the emulators are in `/home/user/os8088/build/` (`martypc`,
  `86box`, `qemu9`) - copy what you need into your own `build/`, never run
  or build in `/home/user/os8088`. Leave no process behind (kill by PID).
* **Seventeen agents share 4 cores**: iterate with `tools/os88rdiff.py` and
  `kernsize --json` (seconds); full builds as `nice make -j1`, one at a
  time in your tree, only to gate a commit. Your `build/` is pre-seeded
  with the base build of all four kernels.
* **Log** one line per milestone to `/home/user/vc-logs/<name>.log`:
  `[<name>] HH:MM STATUS: STARTED|PROGRESS|RUNNING ~Nm|BLOCKED|DONE|FAILED
  <text>`. No `git stash`, ever. Never end your turn before DONE or FAILED
  is logged and the note is committed.

## 2. The agents and what each owns

Ownership is by FILE; **a module section's hunks (`section .modX`) belong
to that module's agent, whatever file they sit in**. A file in no row is
free to whoever reaches it first (say so in TAKEN). What you see in another
agent's files goes in your note's CROSS-FILE with its bytes.

| agent | pass | owns |
|---|---|---|
| **k-vid** | resident | `fsx.inc` (megaseg first), `vga12.inc`, `softgfx.inc`, `viddet.inc`, `vidsel.inc` outside `.modu`, `vidext.inc`, `vxabi.inc`, `mouse.inc`, `mouproto.inc`, `icons.inc`, `snd.inc`, `font*.inc` - the hooks, `gfx_blitp`/`gfx_bdwalk`/`gfx_bdpiece`, the DCC arm |
| **k-wm** | resident | `wm.inc`, `menu.inc`, `toast.inc`, `events.inc`, `clip.inc`, `dskwin.inc`, `desk*.inc`/`dock.inc`/`shutdown.inc` outside their module sections - `menu_drop`, `menu_popup`/`EXT_MENU`, `vid_disp_other`'s callers |
| **k-core** | resident | `kernel.asm`, `memory.inc`, `mod.inc`, `instance.inc`, `sched.inc`, `apps.inc`, `driver.inc` outside module sections, `loader.inc`, `xmem.inc`, `keyboard.inc` outside `.modq`, and the boot-once sections (`boot/`, `boot3.inc`, `.boot2`, `.boot3`, `.ovl`: +87 added) |
| **k-disk** | resident | `disk.inc`, `diskw.inc` outside `.modf`, `diskmut.inc` outside `.modl`, `drvvol.inc`, `lz.inc`, `files.inc`, `filecp.inc`, `fdlg.inc` outside `.modd`, `assoc.inc`, `clu.inc` |
| **k-mega** | resident | `mega.inc`, `megados.inc`, `megapark.inc`, `megares.inc`, `megainit.inc` - msp3 swept these yesterday: start from what the VESA/MCGA work added there (`rdiff-mega.txt`), then msp3's DEFERRED lists |
| **m-ctrl** | modules | CTRL.DRV: `ctrl.inc` and every `.modc`/`.modu` hunk (`cp_vx_attach`, `cp_drv_on`, `cpg_open`, `cp_vid_*`: `.modu` +362); **why it ships unpacked**; KEYBOARD.DRV (`.modq`) |
| **m-cpw** | modules | CPWIDE.DRV: `cpwide.inc`, `cpw_*.inc`, `cpwkit.inc`, `cpwfmt.inc`, CPWIDE.DAT |
| **m-wall** | modules | WALL.DRV (`wallmod.inc`: +161 image, +33 scratch), HIBER.DRV (`hiber.inc`, `hb*.inc`: +134), EXTD.DRV (`.modx`: +105) |
| **m-desk** | modules | DESK.DRV, STIKMENU.DRV, DOCK.DRV, WIN95.DRV, SERIAL.DRV, DISKOPS.DRV, FORMAT.DRV, FSCHECK.DRV and kern_small's FILECP/FDLG |
| **d-vesa** | drivers | `drivers/vesa/` (VESA.DRV, both arms: 4,173 packed, 5,099 on kern_mega - the bank-register paths, the mode table, `vx_*`) |
| **d-other** | drivers | every other directory under `drivers/` (largest packed first: `hddtool`, `ether`, `joystick`, `sound`, `saver`...) |
| **p-video** | packages | `apps/video/` (+1,383), `apps/tracker/`, `apps/modplug/`, `apps/audio/`, `apps/xtmp3/`, `apps/waverack/`, `apps/midirack/` |
| **p-arcade** | packages | `apps/arcade/` (+864; ARCADE-SPEC), `apps/realdmg/`, `apps/c64/`, `apps/apple2/`, `apps/runcpm/` and the other emulators |
| **p-win16** | packages | `apps/win16/` (+608), `apps/dos/` |
| **p-net** | packages | `apps/browser/` (+575), `apps/telnet/`, `apps/ftpd/`, `apps/wirechat/`, `apps/thewire/`, the Weave family |
| **p-games** | packages | `apps/1942/` (226,438 packed - the largest file on any disk), `apps/excitebike/`, `apps/drmario/`, `apps/wire*/` games, `apps/isotron/`, `apps/redline/`, `apps/lemmings/`, every other game |
| **p-office** | packages | `apps/pixel/`, `apps/sheet/`, `apps/word/`, `apps/cword/`, `apps/scribe/`, `apps/notepad/`, `apps/texpad/`, `apps/paint/`, `apps/chart/`, `apps/install/`, `apps/deskclock/` and the other Sticky Apps, every package in no other row |
| **p-sdk** | packages | the shared includes under `apps/` (`os88api.inc`'s macros, `os88ui.inc`, `os88parts*.inc`, `os88sock.inc`, `os88line.inc`, `os88la.inc`, ...), `apps/cc/`'s runtime (`crt0.asm`, `os88thunk.asm` - no ABI change), and `tools/os88pkg.py`/`os88disk.py`'s packing (a better lz4 parse or part order that every package gains from; the kernel's decoder is fixed) |

## 3. The note and the final message

msp3 BRIEF section 4, in `docs/plans/completed/vsp1/<name>.md`: BASE AND
TIP (every kernel/module/package/disk figure you moved, assembled, never
estimated), TAKEN (bytes per section per kernel, PACKED and unpacked for
files, clusters for disks, cycles if hot), REFUSED, DEFERRED (be generous),
WANTS THE OWNER, WANTS AN ABI BREAK, CROSS-FILE, ROWS TO RUN (named, not
run), DEFECTS FOUND. `git add` it, `python3 tools/os88index.py`, commit
both. Your final message is ONE message with the same headings in brief.
