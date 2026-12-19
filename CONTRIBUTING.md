# Contributing to os8088

os8088 is ~14KB of hand-written real-mode 8086 assembly. That sounds
forbidding, and it is — but it is also exactly the kind of codebase a coding
agent is good at, because every rule it has to obey is written down in
[SPEC.md](SPEC.md) and [CLAUDE.md](CLAUDE.md), and every change can be
verified by booting the thing and looking at it.

This guide gets you from a clean machine to a verified pull request using
**Claude Code** or **OpenAI Codex**, on macOS, Linux or Windows. You do not
need to know 8086 assembly to start. You do need to boot what you changed
before you send it.

## The short version

```
git clone https://github.com/jggonz/os8088.git
cd os8088
git config core.hooksPath .githooks     # one-time: enables the secret-scan hook
make                                    # builds all four floppy images
make run                                # boots it in QEMU
claude          # ...or: codex
```

Then tell the agent what you want, and make it read `SPEC.md` first.

## 1. Toolchain

Three tools do everything: **nasm** (assembler), **qemu-system-i386**
(emulator), **python3** 3.11 or newer (the packaging and test tooling, which
imports `tomllib` — Apple's `/usr/bin/python3` is 3.9 and fails every
`make`). Plus `git` and `make`, which you probably have. There is no linker and no cross-compiler —
NASM emits flat binaries directly.

Optional: **gitleaks** (the pre-commit hook wants it), **gdb** (for
`make debug`), **86Box** (for `make xt`, the emulated IBM PC/XT).

### macOS

```
tools/setup-macos.sh               # all of the below, plus the 86Box ROMs
```

...or by hand:

```
brew install nasm qemu python3
brew install gitleaks              # optional but recommended
brew install --cask 86box          # optional, only for `make xt`
```

Xcode Command Line Tools supply `make` and `git` (`xcode-select --install`).

Both spellings work on Apple Silicon and on Intel, and neither wants Rosetta:
Homebrew's qemu is a native arm64 binary that *emulates* x86, and 86Box ships
a universal build. What the script does that the three `brew` lines do not is
**check the nasm and python3 versions** (below; a Homebrew python3 shadowed
by Apple's 3.9 is reported with where it is) and **install the 86Box ROM set**, which is
the step that is easiest to miss — 86Box ships with no ROMs at all, so without
them it launches fine and then every machine in `vm/` fails at the BIOS.
`tools/setup-macos.sh --dry-run` prints what it would do and changes nothing;
`--roms-only` does just the ROM half, for a 86Box installed some other way.

Apple's linker only speaks Mach-O, which is part of why this project uses
`nasm -f bin` and no linker at all — so there is nothing else to install.

**nasm 2.16 is enough here, and that is a difference from `main`.** The 3.0
floor exists for one construct — `call far SEG:OFF` / `jmp far SEG:OFF` as an
*immediate*, which every nasm 2.11 through 2.16.03 rejects with *mismatch in
operand sizes* — and this branch has none of it: SPEC.md §33 retired far code
along with `kernel/farcall.inc`, and SPEC.md §28 moved the Task Manager out to
`apps/taskmgr`, and those two files were where the form lived. Every far call
left is memory-indirect (`call far [bx+DRVR_DISP]`), which 2.x has always
taken. Verified: a clean `make` under 2.16.01 assembles the whole tree with
zero warnings and reproduces every artifact this branch used to ship, byte for
byte. Homebrew's nasm is 3.x and is fine too; nothing here needs it.

**A floor of 2 does not make 3.x equivalent, and there is a soak row about
that.** nasm 3 *refuses* constructs 2.x accepts — `add di, mod_fp -
mod_tab*7` in `kernel/mod.inc` is `invalid operand type` there and silent
under 2.16 — so the tree can be assembled every day by 2.16 here and be
un-buildable for everyone whose only assembler is 3.x. That has happened
(commit 799c5a9). `python3 tools/os88test.py soak -k nasm3` is the gate:
it assembles the shipped set, `kern_small`, the `APP_SMALL` package arms,
`kern_emu` and every knob arm with an nasm 3, in a build tree of its own.
It needs one to run and **SKIPS** without one, which on Linux means building
it — no distribution packages a 3.x yet (Ubuntu noble is 2.16.01, Debian
trixie 2.16.03). One command:

```
tools/setup-nasm3.sh
```

It probes first, so on macOS — where `brew install nasm` is already 3.x —
it exits at once having done nothing; on Linux it clones, builds and prints
the `export OS88_NASM3=` line to paste. `python3 tools/os88soak.py check`
says which of the two you are in.

**Do not do it by hand in a container.** The four lines that used to be
printed here are correct and still do not work there, because the route has
three traps that each report as something else — a proxy that refuses
`nasm.us` while GitHub's own 403s make it look like the whole network is
down, a git tree that ships no `configure`, and a `/dev/null` that is a
regular file and silently corrupts the `config.status` autoconf generates.
The script checks all three *before* it clones;
docs/MARTYPC-DEBUG.md's *An nasm 3 in a fresh container* is the account.

### Linux

Debian / Ubuntu:

```
sudo apt install nasm qemu-system-x86 python3 make git
```

Fedora:

```
sudo dnf install nasm qemu-system-x86 python3 make git
```

Arch:

```
sudo pacman -S nasm qemu-system-x86 python make git
```

The `python3` has to be **3.11 or newer**, which an older release's archive
is not (Ubuntu 22.04's is 3.10): install a newer one and put it first in PATH
as `python3`. `tools/setup-linux.sh --check` says which you have.

gitleaks: your distro may package it (`apt install gitleaks`,
`pacman -S gitleaks`); otherwise grab a release binary from
[gitleaks/gitleaks](https://github.com/gitleaks/gitleaks) and put it on PATH.

`make run` opens a QEMU window, so you want a desktop session. Over SSH or in
a container, use `make test` (headless) and drive it over QMP — see §4.

### Windows

Use **WSL2** and follow the Linux instructions inside it. This is not a
stylistic preference:

- `tools/qmp.py` talks to QEMU over a **Unix domain socket**, and `make test`
  passes `-daemonize`, which QEMU for Windows does not support. The scripted
  test flow — the only test flow this project has — does not run natively.
- The Makefile and the git hook are POSIX shell.

So:

```powershell
wsl --install -d Ubuntu          # then reboot, open Ubuntu
```

and inside the Ubuntu shell, install the Linux packages above and clone the
repo **into the WSL filesystem** (`~/os8088`, not `/mnt/c/...`) — builds on
the Windows drive are slow and mangle file modes.

WSL2 on Windows 11 shows GUI apps natively, so `make run` opens a real QEMU
window. On Windows 10 without WSLg, stick to `make test` plus screendumps.

If you genuinely want a native Windows build, `nasm`, `python3` and QEMU all
exist for Windows and `make` works under MSYS2 — but you are on your own for
the test tooling, and please don't send patches that break the POSIX path.

## 2. Install an agent

### Claude Code

```
npm install -g @anthropic-ai/claude-code
```

or the native installer — macOS/Linux/WSL:

```
curl -fsSL https://claude.ai/install.sh | bash
```

Then run `claude` from the repo root. It picks up
[CLAUDE.md](CLAUDE.md) automatically: the hard rules, the build commands, the
testing quirks. Docs: <https://docs.claude.com/en/docs/claude-code>.

Useful in this repo:

- `/init` is already done — don't regenerate CLAUDE.md, edit it.
- Plan mode (shift-tab) before anything touching the scheduler or the window
  manager. Those two break in ways that only show up as a hang.
- `claude --permission-mode acceptEdits` if you're tired of approving edits to
  `.inc` files; keep approvals on for `Bash` so you see what it boots.
- Project skills in `.claude/skills/` cover releases, C ports, native game
  ports, fork reviews, stale PR refreshes, functional checks, colour faces
  and hardware-style faces. For vehicle audio, use
  [`/engine-sounds`](.claude/skills/engine-sounds/SKILL.md) to render and
  preview engine sounds. Codex discovers the same sources through
  `.agents/skills/`. The
  [shared runtime guide](docs/AGENT-SKILLS.md) explains both hosts.

#### Porting a program with the agent

`apps/cword` — Microsoft Word 1.1a, in C — was built by porting: the
original's source next door, this tree's C toolchain (SPEC.md §73), and a
coding agent finding out, one obstacle at a time, what would and would not
carry across a 16-bit compiler, a 60KB segment and a 4.77 MHz machine.
`.claude/skills/port-to-os8088/` is that experience turned into a procedure,
so the second port does not rediscover the first one's problems.

```
claude                                  # from the repo root, on Opus 5 or Fable 5
> /port-to-os8088
```

What happens, and what it needs from you:

1. **It checks the runtime.** Claude Code retains its Opus 5/Fable 5 model
   gate. Codex uses the current session model and native delegation. Both
   preserve the independent review and verification stages.
2. **It asks where the original is.** Either it scans this directory and the
   one above for git checkouts and lets you pick, or you give it a list of
   repositories to clone into a scratch directory. The reference source stays
   *outside* this repo; the port quotes strings, tables and formats and cites
   the file.
3. **It scouts, with a team of agents** (this is the "ultracode" multi-agent
   orchestration; invoking the skill authorises it), and drafts a plan: which
   file of the original is the authority for each menu, key, dialog and
   status field; what ships, what is present-and-greyed with the fact that
   greys it, what is left out; the byte budget against the 60KB segment and
   whether an overlay is needed from day one; the API thunks to add; the
   order of the waves; how it will be verified.
4. **It asks you only what is yours to decide** — the package name, a scope
   cut that changes what ships, which of two file formats, whether to spend an
   API slot, which reference wins when two disagree — with its recommendation
   first. Everything else it decides and writes into `SPEC.md` (a new section,
   before the code, as always) and `docs/plans/<NAME>-PORT-PLAN.md`.
5. **It builds one wave at a time**: an implementer builds through the
   compiler gate and the host harness and boots the result; three reviewers
   check the four C rules and the budget, the redraw cost, and fidelity to
   the source; a verifier boots it again and looks. Each wave is committed. A
   wave that hits a real decision comes back to you as a question, and the
   wave re-runs with your answer.
6. **It finishes**: the three floppy geometries, the 86Box machine if you
   want one, the README and SPEC paragraphs, `make clean && make`, and a pull
   request whose body says how it was verified, with cropped screendumps.

Read `.claude/skills/port-to-os8088/LESSONS.md` before you start, even if
you are going to drive the port by hand instead. It is the list of what the
CWORD port hit — the compiler's silent narrowing of `float`, the segment
ceiling arriving mid-feature, the dialog that drew its OK button on the
desktop on a 200-line screen, the stale QEMU answering with the old image —
and what each one cost to find.

You can also run any single piece by hand: the two workflow scripts under
`.claude/skills/port-to-os8088/workflows/` take their inputs as `args`, and
the skill file says what to pass. A host with `Workflow` executes them there;
Codex follows their prompts, schemas and stage dependencies with native agents
as described in the shared runtime guide. They are not standalone Node scripts.

#### Reviewing a pull request that comes from a fork

Most substantial work on os8088 arrives as a pull request from someone's fork,
cut from a `main` that has since moved: large, long-lived and usually
conflicting. `/review-fork-pr <PR#>` is that review as a procedure.

```
claude                                  # from the repo root
> /review-fork-pr 92
```

It reads the PR's topology first — whose fork, which branch, whether
"allow edits by maintainers" is on, because that decides whether the fixes can
go back to the contributor's branch at all — fetches the PR into a scratch
worktree so your own checkout stays usable, merges `main` into it and resolves
the collisions git reports *and the ones it does not* (a duplicated SPEC
section number merges perfectly cleanly and `checkdocs` cannot see it), then
reviews the result with a team of agents split by subsystem, every finding
adversarially verified by a second agent that tries to refute it. It stops
there and shows you a plan. Nothing is written to your repo, the fork or the
PR until you answer.

After you approve, it applies the fixes — minimal, in the contributor's style,
declining anything that turns out not to be real — verifies them (both
kernels, the size guards, all three disk geometries, a boot, the 1bpp adapter,
and whatever gate the feature owns), pushes them to the contributor's branch
so the PR itself becomes mergeable, and posts a comment that explains each fix
in terms of what would have gone wrong for a user. Merging is always yours.

`.claude/skills/review-fork-pr/LESSONS.md` is what seven of these reviews cost
to learn, and is worth reading even if you review by hand: the git mechanics
that silently do the wrong thing (a push to `origin` that leaves the PR
untouched), the defect class unique to a long-lived fork (a guard `main` added
after the fork point is simply absent, with no conflict reported), and the
memory-safety patterns these PRs have actually shipped.
[`docs/UPSTREAM.md`](docs/UPSTREAM.md) is the same cycle seen from the fork's
side, and binds both.

### Codex

```
npm install -g @openai/codex      # or: brew install codex
```

Then run `codex` from the repo root. It reads the tracked
[AGENTS.md](AGENTS.md), which carries the same repository rules as
`CLAUDE.md`. The tracked `.agents/skills/` symlinks expose every shared
skill without a separate installation or copied instructions. For example:

```
codex
> $port-to-os8088
> $functional-check 123
```

Use `/skills` to inspect the discovered skills. Codex can also select a skill
from its description; `$vga-face` remains explicit-only. If newly added skills
do not appear, restart Codex. See [the shared runtime guide](docs/AGENT-SKILLS.md)
for tool mappings, delegation and session notes.

Docs: <https://learn.chatgpt.com/docs/build-skills>.

### Any agent

The four files that matter, in order:

| file          | what it is                                                  |
|---------------|-------------------------------------------------------------|
| `SPEC.md`     | the binding contract — every symbol, register contract, constant and data layout. **Update it before changing an interface, not after.** |
| `CLAUDE.md`   | the working brief — hard rules, build/test commands, the quirks that cost someone an afternoon. |
| `PERFORMANCE.md` | the target machine — a 4.77 MHz 8088, which your emulator is ~1000× faster than. Calibration numbers, the standing budget every redraw path was measured down to, and the three visible defects QEMU cannot show. **Read it before changing anything that draws or loops.** |
| `README.md`   | what the OS does and how, for orientation.                   |

## 3. Rules an agent will break if you don't tell it not to

These are in `CLAUDE.md`, but they're the ones worth repeating to a model that
has read a lot of modern x86:

- **8086 only.** `cpu 8086` plus `-w+error` means NASM rejects anything newer:
  no `pusha`/`popa`, no `push imm`, no `shl reg, imm` other than 1 (use CL), no
  `movzx`, no 32-bit registers. If the build fails with a warning-as-error
  about the CPU level, the agent reached for a 186+ instruction.
- **Near model.** CS = DS = `KERNEL_SEG` (0x0060) for the kernel and every
  task; **SS = `LOW_SEG`**, because the task stacks live outside the kernel
  segment — so `[bp+disp]` addresses SS, and a kernel pointer held in BP needs
  an explicit `ds:` override. Kernel calls are near; a loaded package owns its
  own segment and crosses the boundary by far call in one direction and
  through its header's dispatcher in the other. ES is scratch but must be
  restored.
- **Register discipline.** Every public routine preserves all registers except
  its documented outputs. ISRs push DS/ES, load DS = KERNEL_SEG and `cld`
  before string ops. Critical sections are `pushf`/`cli` … `popf` — never
  `cli` … `sti`, which would enable interrupts inside a caller that had them
  off.
- **.bss discipline.** Big buffers go in `section .bss`. NASM's section state
  persists across `%include`, so any `.inc` that opens `.bss` must switch back
  to `.text` before it ends, or the *next* include's code lands in .bss and
  vanishes.
- **Label hygiene.** One flat namespace. Every module-internal label carries
  its module prefix (`vga_`, `mou_`, `sch_`, `wm_`, `inst_`, `menu_`, `ui_`,
  `dsk_`, `ld_`, `fm_`, `ico_`, `desk_`, `dock_`) or is a NASM local label.
- **Memory budget.** Kernel image + .bss must stay below offset 0xA000, where
  the loaded-program pool starts. A build-time assertion in `kernel.asm` fails
  the build if you cross it. When it fires, the fix is smaller data, not a
  bigger budget.
- **Every file in `kernel/` is live.** The five pre-GUI text-shell relics that
  used to sit here unincluded — `video.inc`, `keyboard.inc`, `string.inc`,
  `gfx.inc`, `kernel-shell.asm.bak` — are deleted. This bullet used to say
  "don't edit the dead modules, agents love finding them and fixing them",
  which is a warning a repository should not need twice: deleting them is
  cheaper than telling everyone who arrives to ignore them.

## 4. Verifying — the part that isn't optional

There are no unit tests. Testing means booting the OS and driving it.

```
make test                                                # headless + QMP socket
python3 tools/mouse.py build/qmp.sock to 42 8            # File in the menu bar
python3 tools/mouse.py build/qmp.sock down               # menus need a press...
python3 tools/mouse.py build/qmp.sock to 60 27           # ...drag onto the item...
python3 tools/mouse.py build/qmp.sock up                 # ...and a release
python3 tools/mouse.py build/qmp.sock click 180 150      # ordinary clicks
python3 tools/qmp.py  build/qmp.sock 'sendkey h'
python3 tools/qmp.py  build/qmp.sock 'screendump /abs/path/shot.ppm'
python3 tools/qmp.py  build/qmp.sock 'quit'              # or: kill $(cat build/qemu.pid)
```

Then *look at the screendump*. Both Claude Code and Codex can read the image
back — convert it if your agent prefers PNG (`sips -s format png shot.ppm`
on macOS, `convert shot.ppm shot.png` with ImageMagick elsewhere).

Quirks that have cost real time, all of them still true:

- **Never inject raw HMP `mouse_move`.** QEMU's msmouse backend truncates
  large deltas — big negative ones flip positive. Always go through
  `tools/mouse.py`, which chunks moves to ≤60px and derives an absolute
  position by pinning against the kernel's edge clamp first.
- **Menus need press / move / release**, not `click`.
- **Double-clicks** compare birth ticks with a ~0.5s window, so two separate
  `mouse.py click` invocations are too slow. Position with `mouse.py to X Y`,
  then send both clicks over one connection:
  `python3 tools/qmp.py build/qmp.sock 'mouse_button 1' 'sleep 0.08' 'mouse_button 0' 'sleep 0.12' 'mouse_button 1' 'sleep 0.08' 'mouse_button 0'`.
- **Crop before concluding nothing happened.** One revealed 16px Minesweeper
  cell is invisible in a full 640×480 screendump. Agents will confidently
  report "the click was lost" from a thumbnail.
- **Boot is clean** — nothing is running. Anything you want to click has to be
  launched from a menu first.
- **Both geometries.** Every image is built twice, 1.44MB (QEMU) and 360KB
  (86Box / a real XT). If you touched the boot path or the FAT driver,
  check both.
  Only QEMU is routinely verified; `vm/xt/86box.cfg` keys are best-effort
  guesses and 86Box rewrites its own preference keys on exit.

A pull request that says "builds cleanly" but was never booted is not
verified. Say what you actually ran.

## 5. Prompts that work

Vague asks produce plausible assembly that hangs the machine. Concrete ones,
with the contract named, produce patches:

> Read SPEC.md §7 and kernel/sched.inc. Add a task-priority field to the task
> record. Update SPEC.md's task-record layout table first, then the code. Keep
> it 8086-only, preserve register discipline, and rebuild with `make` — the
> size assertion has to still pass.

> Write a new loadable package in apps/, modelled on apps/hello/. It should
> register one window that draws a rotating line. Use apps/os88api.inc for
> every kernel call, remember packages are relocatable so addresses may only
> appear as whole 16-bit words, and append it to the Makefile's apps-disk
> package list (the root-directory order is pinned — mines first, hello
> second, and so on — because tests click files by row).

> `make test`, open File → Note Pad, type "hi", screendump it, and show me the
> cropped text area. Use tools/mouse.py, not raw mouse_move.

And when it goes wrong, the two debugging tricks that pay off here: a
`cli`/`hlt` at a suspect offset to see whether execution reaches it, and
`tools/qmp.py`'s `xp` for reading guest memory. Note that `nasm -l` lists
.bss addresses *section-relative* — the real guest address is the listing
offset plus the kernel text size; getting that wrong reads a permanent 0x00
and looks like a broken feature.

## 6. Before you commit

```
make clean && make          # both geometries, no warnings (-w+error is on)
```

- **Update SPEC.md in the same commit** if you changed an interface, a
  constant, or a data layout. SPEC.md is the contract; drift is the one bug
  that costs everyone.
- **Enable the secret-scan hook** if you haven't: `git config core.hooksPath
  .githooks`, and install gitleaks. Without gitleaks on PATH the hook warns
  loudly and lets the commit through rather than making commits impossible;
  with it, credential-shaped data is refused. `SKIP_GITLEAKS=1 git commit`
  bypasses it deliberately (for fixtures that are *meant* to look like keys).
- **Don't commit `build/`.** It's gitignored; keep it that way.

Commit messages here are a subject line that says what changed, then a
paragraph or two on *why* and what it cost. Look at `git log` for the shape.
If an agent wrote the patch, a `Co-authored-by:` trailer is welcome and
normal — several commits in this repo have one.

## 7. Pull requests

Fork, branch, open the PR against `main`. `.github/CODEOWNERS` auto-requests
review from @jggonz.

A good PR body says (`.github/pull_request_template.md` lays it out):

- what changed and why;
- which SPEC.md sections moved;
- **how you verified it**: the exact commands and the suite rows that cover
  the change;
- whether you checked the 360KB build or only QEMU;
- **screenshots of the change, which are REQUIRED** whenever it changes what
  the machine draws.

**Screenshots are not optional.** A pull request that touches `apps/`,
`kernel/`, `drivers/`, `faces/` or `boot/` needs screenshots in its
description, or a `No visible change: <why>` line saying why it has none.

- Take one screenshot for each adapter the change reaches: VGA, CGA and
  Hercules, plus EGA where it has its own layout.
- Crop and zoom a small change (`tools/shot.py out.png --crop X,Y,W,H --zoom N`).
- Show before and after when something changed rather than appeared.
- Take them on the glass, in QEMU, MartyPC, 86Box or on real hardware, and say
  which one under each picture. A host-side render is labelled as one.
- Commit them under `docs/<subject>/` on your branch and link them as
  `https://raw.githubusercontent.com/<you>/os8088/<commit SHA>/docs/...`, or
  drag them into the description on github.com.

When there is truly nothing to see (a host tool, a gate, docs, a refactor whose
pixels are identical), write one line in the Screenshots section:
`No visible change: <why, and what showed it>`. The check accepts that line
instead of a screenshot.

Things that won't merge: 186+ instructions, anything that breaks the 256KB /
0xA000 budget, changes to interfaces without the matching SPEC.md update, and
features that only work in QEMU when they didn't have to be.

## Questions and security

Ordinary questions and ideas: open an issue. Anything exploitable against a
*host* machine — the Python tooling parses untrusted `.o88` packages and
floppy images — goes through private vulnerability reporting instead; see
[SECURITY.md](SECURITY.md). Guest-side findings ("a package can overwrite the
kernel") are by design and belong in issues, not advisories.
