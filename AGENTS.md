# AGENTS.md

Guidance for Codex and other coding agents working in this repository.

Keep AGENTS.md and CLAUDE.md identical below their introductions.

## Start here

os8088 is a floppy-booted GUI OS for the Intel 8086. The performance target is
a 4.77 MHz IBM PC/XT. Call the DOS implementation in `apps/dos/` and `kerndos/` “DOS”.

1. **Read [docs/INDEX.md](docs/INDEX.md) before designing a mechanism.** Look up
   the existing OS API, shared include and closest shipped package. Reuse their
   conventions. Regenerate the index with `python3 tools/os88index.py` after
   adding a slot or package.
2. **Update the binding contract before changing an interface.** A bare § refers
   to [SPEC.md](SPEC.md). It defines symbols, registers, constants and layouts.
   §4 maps kernel modules to their owners.
3. Before making an ancestry claim, check whether the clone is shallow and
   follow [docs/UPSTREAM.md](docs/UPSTREAM.md).

| When working on | Read |
|---|---|
| Memory budgets, task stacks or movable claims | [Kernel memory](docs/KERNEL-MEMORY.md) and [heap claims](docs/HEAP-CLAIMS.md) |
| Emulator selection or a feature that seems untestable | [Testing matrix and recipes](docs/TESTING.md) |
| Driving MartyPC, testing Hercules or using a period BIOS | [MartyPC](docs/MARTYPC-DEBUG.md), [Hercules](docs/HERCULES-TESTING.md), [86Box](docs/86BOX.md) |
| Running the protected-mode kernel | [Bochs](docs/BOCHS.md) before running `kern_mega`. QEMU can accept code that faults on a 286. |
| Adding a suite row or building a C package | [Writing tests](docs/WRITING-TESTS.md) or [C toolchain](docs/C-TOOLCHAIN.md) |
| Debugging a DOS program | [DOS trace comparison](docs/DOS-DEBUGGING.md) |
| Requesting a hardware run or investigating a hardware-only bug | [Field machines](docs/FIELD-MACHINES.md) and [field notes](docs/FIELD-NOTES.md) |
| Helping a user write or boot live media | [Live media guide](docs/LIVE-MEDIA.md), maintained against §80 |
| PageDesk | [PageDesk contract](docs/PAGEDESK-SPEC.md), especially segment caps, `pdstk` and `pdkgate` |
| Weave, Loom or their formats | [Weave contract](docs/WEAVE-SPEC.md). Section 1.2 requires sharing common source by inclusion. |

## Commands

On a new host run `make deps` first. Use Python 3.11+ and install Cargo for
MartyPC. Build MartyPC at session start when using it. Diagnose a run stalled
past about 180 seconds.

| Command | Purpose |
|---|---|
| `make help` | Targets, knobs and VM profiles. The Makefile comment beside each rule gives the details. |
| `make` | Shipped images, documentation gates and fast tests. Build on-demand C, application and gate targets explicitly. |
| `make marty` | Cycle-accurate 8088 emulator |
| `make run` / `make test` | Interactive / headless QEMU, the latter with QMP at `build/qmp.sock` |
| `make small` / `make emu` / `make mega` | Kernel variants |

Build knob kernels in a **private** `BUILD=<dir>` with `tools/os88build.py`.
Even `make -n` can delete kernel and boot binaries when parsing changed knob
stamps. Symbol lookup requires a byte-identical kernel and matching
`--define` or `OS88_DEFINES`. Select `KHP_*` hot paths in `kernel/kernel.asm`,
use `tools/os88knob.py merge` for a new knob, and check the disabled build
and remeasure when enabling one.

Keep build products and fetched data out of git. The binary exception is
ARCADE’s ROM-free translated parts in `apps/arcade/prebuilt/` (ARCADE-SPEC 1.6).

## Hard rules

- **Assembly (§1).** Use `cpu 8086` and `-w+error`. Kernel near code has
  CS = DS = KERNEL_SEG and task stacks have SS = LOW_SEG. BP defaults to SS,
  so a kernel data pointer in BP needs `[ds:bp+…]`. Enter `.cold` by far call.
  Use bare section directives, return to `.text` at the end of each include,
  and prefix module labels or use NASM locals.
- **Registers and interrupts.** Preserve registers except documented outputs.
  ISRs save DS/ES, load DS = KERNEL_SEG and use `cld` before string ops.
  Preserve interrupt state with `pushf`, `cli`, then `popf`.
- **Memory (§2.8).** Before spending resident bytes, apply the [on-demand module
  test](docs/plans/completed/ONDEMAND-PLAN.md). If the system disk can be
  required without interrupting the user, keep only the menu item, greying
  predicate and thunks resident. Check loader dependencies against the
  [module split](docs/plans/completed/KERN-SMALL-MODULE-SPLIT.md). Ship the
  module’s drop path with it or document its lifetime in `tests/moddrop.txt`.
- **Kernel budgets.** Compare `tools/kernsize.py` before and after. Big, small
  and mega have resident budgets of 100, 64 and 68 KB respectively. Respect
  the 64 KB code window and small’s 57.5 KB ladder limit (70.5 KB free on a
  128 KB machine). Run `make budget-check` before a PR or release. Raising a
  limit requires the requester’s decision. Include mega in feature design
  unless the owner agrees otherwise. Use `PKG_MEGA` for mega-only package
  code and support the shipped build or refuse via `OS88_MEGA_REFUSE` (§20.18).
- **On kern_mega, RAM is RAM.** kern_big runs in real mode, where memory
  above 640 KB is reachable only through copies. kern_mega runs in protected
  mode, and its `.cold` and `.mega` (and packages) execute from above 1 MB,
  so a byte gained there is worth almost what a conventional byte is. Price
  kern_mega changes and size passes over every section, `.mega` included.
  `MEGA_RESIDENT` is the budget line, not the measure of cost.
- **386+ means every 386 and later (§41.1, §141.2).** Protected-mode and
  32-bit code must run on the 386SX, the 386DX, the 486 and every later CPU.
  Test the tier as `>= CPU_386` (`jae`/`jb`), never as equal to it, and assume
  no later opcode (a 386 has no `BSWAP`), no 387 and no 32-bit bus. Under
  `CPU_F_PM` a segment is a selector, so reach into a claim with `OSAPI_SEG`
  `SEG_SUB`, never by adding paragraphs. Check `386sx-doom` and a 486 profile
  (`486-vlb`) on 86Box. QEMU accepts code that faults on a real 386.
- **Heap (§50, §66).** Request the bytes needed with `OSAPI_MEM_P`. Claims
  round to 512 bytes and start pinned. `OSAPI_MEM_MOVABLE` requires a relocation
  proc that updates all references. Packages declare `OS88_REGION_MOVABLE`
  and mark worker spawns `OS88_WORKER_RESTARTABLE`. The exception list in
  `tests/movable.txt` may only shrink.
- **Package ABI (§20).** Call out through API cells. Callbacks return near and
  enter with ES = KERNEL_SEG, so use `[es:bx+W_W]` for window fields. For SDK
  changes record the reason with `python3 tools/abilock.py --update "why"`.
  Bump `PKG_FMT` or `DRV_VER` when previously built software loses compatibility.
- **Package I/O (§12.8, §20.6, §72).** Use the socket ABI in `apps/os88sock.inc`
  through `ETHER.DRV`. Driver-call buffers live in the package segment. Workers
  stage data and publish readiness last. The UI task handles files on
  `OSAPI_WM_ONWAKE` and clears readiness last (`apps/ftpd/`). Wrap a multi-transfer
  operation in one `OSAPI_FS_OP` progress bar with total bytes, closing with zero.
  Align every disk-visible buffer base to 512 bytes.
- **C (§73).** Keep addressable objects static and frames under 96 bytes.
  Avoid struct copies, by-value struct arguments/returns and string instructions
  that assume ES = DS. The toolchain excludes `long`, `float`, `double`,
  bit-fields and anonymous unions. Split cold code into `ovl_*` functions
  when a segment fills. Keep data resident and never take an overlay function’s address.
- **Display (§6, §39, §47, §59).** Clip and anchor using `vid_w`, `vid_h` and
  `vid_stride`. Gate `.vga` code with a registered adapter check
  (`tests/vgarefs.txt`). Inspect drawing and disabled states on a 1bpp adapter.
  Draw text and its ground once with `font_run`. Transparent sites must fit
  §6.6.2 and the shrinking `tests/textsites.txt` registry. Use `TOASTSTR`
  for static toasts and justify dynamic ones in `tests/toastdyn.txt`.

## Performance

Count drawing primitives and glyph cells per interaction. Repaint only damaged
regions, write each pixel once, and check the standing redraw budget in Part 5
before changing a paint path. These 5150 estimates help price a design.
Consult Part 2 before quoting a measurement. [PERFORMANCE.md](PERFORMANCE.md)

| Operation | Approximate cost |
|---|---|
| Small graphics primitive | 756 µs representative fixed cost, varies by primitive and span |
| Coalesced direct VGA 4bpp blit run | 377 µs |
| 8×8 glyph / 78-cell text row | 900 µs / 71 ms |
| OS API far call / near call and return / task yield | 46.7 / 11 / 693 µs |
| BIOS floppy transfer | 400 ms per call |

Measure before and after speed changes. Label call-count estimates. Use
`apps/os88pit.inc`’s `pit_now` for guest timing and MartyPC cycles for XT speed.
Size ranges for the slowest machine and accumulate into 32 bits before a
16-bit counter wraps. Degrade or grey features on measured capability
(`OSAPI_CPU_INFO`, §47). For visible redraw, double-draw flash and input
overrun, use `flicker()` and `pace()` (Parts 3.1/3.2). Part 7 covers verification
and Part 9 holds field measurements.

**Fullscreen VRAM games (§53, §109.5).** Direct VRAM belongs inside
`OSAPI_FSX_RUN`. Windowed games use desktop damage and clipping. Use the
offered mode and live geometry, check `OSAPI_FSX_PAGE` carry before writing
page 1, and keep a single-page path for CGA/EGA mono and dual-card Hercules.
Cache damage per page, draw the hidden page, flip once and restore page 0 on
exit. On one page, wait for retrace and write short changed spans. Keep fixed
physics steps separate from presentation. Service the UART during waits,
guard the rate hook until ready, and support `kern_small`’s rate-hook refusal.
Follow §53.2.2 for stack, interrupt and call restrictions. Measure display
frames and physics steps separately during active play on MartyPC. Exercise
serial traffic when its service budget changes. See `wireballvideo`,
`wireballphysics` and Set 160. [Renderer](apps/wireball/wbvideo.inc) ·
[Game loop](apps/wireball/wireball.asm) · [Serial hook](apps/wireball/wblink.inc)

## Testing

- **During waves**, every role runs host builds and checks, names affected
  rows from `tests/suite.py`, and may boot once to inspect the UI. Include
  the small build and kernel sizes for kernel changes. Defer all soak rows
  and `test-full`, including direct, background and equivalent scratch runs.
  Only a measurement needed to choose a design runs early, once. Record it.
  MartyPC cycle counts are independent of host load.
- **After the last batch**, run the deduplicated union with
  `python3 tools/os88test.py soak -k <row> -k <row>`, including any baseline
  A/B leg, then `make test-full` once before merge. After a fix, rerun failed
  rows. Repeat `test-full` only if the fix reaches outside them. The entire
  soak tier requires an explicit owner request and `--user-asked`. Keep a
  waiting task alive for detached `os88soak.py` runs in containers.
- **Drive the guest** through `tools/os88ui.py` using names and guest state.
  Use the guest clock for waits. New rows need a measured `secs`, the right
  tier and a deliberate failure to prove the check. For QMP, match mouse
  geometry to the adapter and press, drag and release menus. Crop and zoom
  small changes with `tools/shot.py`.
- **Check the instance** if QEMU reports a PID-file collision. An old guest
  may still answer on the socket. Verify the process, disk and start time
  before stopping that instance. Give NASM temporary files for `-o` and
  `-l` to avoid unlinking or replacing `/dev/null`.
- **Sweep for orphans at the end of every build-out.** Before reporting a
  build, wave, fan-out or test pass finished, list leftover processes
  (`ps -axo pid,ppid,etime,%cpu,command | grep -E 'martypc_headless|qemu-system|86Box|os88test|os88soak'`).
  A parent PID of 1 marks an orphan, but also check its disk path and start
  time: another session may own a live one. Stop the orphans your work
  started, and report any others to the owner instead of killing them.

## Building an app or game in waves

Unless the user specifies another workflow, follow the [WireFleet plan](docs/plans/WIREFLEET-PLAN.md)
and [build diary](docs/HOW-WIREFLEET-WAS-BUILT.md).

1. Fetch the current base. Work on a named feature branch in a separate
   worktree, leaving the existing checkout and running VMs alone.
2. Map existing facilities, write the contract, then write checked delivery
   stories in `docs/plans/` with user-visible outcomes and verification per wave.
3. Open one draft PR for the foundation. Commit and push each reviewable wave
   to it and update its checklist with actual evidence. Continue authorized
   stories and merge only on the user’s instruction.
4. For generated artwork, retain the selected source and exact prompt, convert
   deterministically on the host, and supply explicit mono assets where needed.
   Keep a linked “How It Was Built” diary of decisions, pictures and measured
   results as work proceeds. Website publication needs separate authorization.
5. Use the testing schedule above. Verify supported adapters, sound/link setups
   and resource cleanup. Record hardware-only limits and keep unfinished stories open.

For shared skills read [docs/AGENT-SKILLS.md](docs/AGENT-SKILLS.md).
`.agents/skills/` links to the maintained `.claude/skills/`. Preserve the
review stages, authorization gates and final pass on either host.
`vga-face` is manual-only.

## Pull requests show the change

For a visible change, put screenshots of the current PR head in the description,
one per affected adapter. Identify the emulator or hardware, show before/after
for changed visuals, and use pinned image links for repository-hosted captures
outside `build/`. PRs touching `apps/`, `kernel/`, `drivers/`, `faces/` or
`boot/` without a visual change need a `No visible change: <why>` line.
Follow the [PR template](.github/pull_request_template.md).

## Keep the installer current

When a release adds, renames, moves or retires a disk image or driver,
update the matching Setup disk, media prompts, driver guidance, Install
manual and release archive inventory together. During every release, review
the displayed kernel edition, disk names, package sources and release notes
against the actual packed images. Check the floppy, USB and CD entries in
Imager against the release inventory. Boot both installer editions and verify
the copy and installed boot on a disposable target. Follow the repository's
`release-os8088` skill for the release checks.

## Layout and package pipeline

- `boot/` holds the two-stage loader. `kernel/kernel.asm` assembles kernel
  modules. Everything in `apps/` ships. Put nonshipping gates and benchmarks
  in `tests/`. Driver and C SDK contracts are in §51 and §73.
- Assemble packages at org 0. `tools/os88pkg.py` validates the image without
  relocation. Use PARTS for embedded data or extra segments (§20.12). Shipped
  files are normally compressed. For host checks of assembly, size or BSS,
  unwrap with `os88pkg.image_unwrap` or `os88drv.image_unwrap`. Treat bytes
  read from FAT12 media as untrusted.
- Check **all four geometries** (360 KB, 720 KB, 1.2 MB and 1.44 MB) for
  boot, FAT or layout changes, including on-demand application disks. New
  images need coverage in `t_image`, `t_diskverify`, `t_canary` and
  `t_blobruns`. Verify the boot canary crosses a head on every geometry (§18.93.1).
- Follow §24 for disk placement. At 360 KB, use subject disks and a separate
  media disk for `BEVERLY.MOD`. Inclusion on the curated apps disk is a dated
  decision. Core packages also ship on the system disk. `THEWIRE.O88` is
  system-only and omitted on small (§92). Store app state in `SYSTEM/APPDATA/` (§19.9).
