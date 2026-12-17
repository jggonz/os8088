---
name: port-win16-app
description: Bring an existing Windows 3.x program - the user's own copy, run unmodified - up on os8088's WIN16 layer (SPEC.md 124) until it works and looks like it does on real Windows 3.1, the way WordPerfect 5.2 for Windows was (PR #464). Sets up a finished Windows 3.1 reference with the program installed by its own installer, harvests the same files into a kit outside git, censuses its imports, pushes WIN16 through each wall with a generic, SPEC-first fix and a fixture row, then a functional QA round and a UI parity round against Windows 3.1 on each adapter, and a PR with side-by-side screenshots uploaded, never committed. Use when the user asks to port, run, bring up or "get working" a Windows 3.0/3.1 program (an .EXE, an installer, a CD title) on os8088 or WIN16. For a program to be REWRITTEN as a native C package use port-to-os8088; for the Windows reference machines alone use win16-reference.
---

# Bring a Windows 3.x program up on WIN16

Before starting, read the [shared runtime guide](../../../docs/AGENT-SKILLS.md)
for Claude Code and Codex tool mappings.

**"Port" here means the program runs UNMODIFIED.** WIN16 (SPEC.md §124)
loads the user's own `.EXE` and libraries, and every change is made in WIN16,
so it reaches every program that makes the same calls. Nothing is recompiled
and nothing of the program enters the repository.

**"100% working" means three checks, and the PR shows each one:**

1. **Every flow on the user's list works end to end.** Examples: start the
   program, type, use each menu, open, save, print or refuse cleanly, exit.
   Each is checked by driving the real UI in emulation.
2. **It looks like Windows 3.1** inside os8088's frame, on every adapter
   compared. The proof is side-by-side screenshots against a real Windows
   3.1 running the same files.
3. **Nothing else regresses.** Each fix is in SPEC, is generic, and has a
   fixture row that fails without it. Every WIN16 row, `test-full` and
   `budget-check` pass.

Files beside this one:

| file | what |
|---|---|
| [`LESSONS.md`](LESSONS.md) | the traps the WordPerfect work paid for, each with its rule. **Read all of it before step 1.** |
| [`scripts/w16app.py`](scripts/w16app.py) | the toolkit: `refcheck`, `harvest`, `lacks`, `mkimg`, QEMU driving (`start`, `key`, `type`, `typewait`, `mouse`, `shot`, `quit`), `compose`, `nedis` |

The worked example is in the tree. Read it before planning:

- `docs/plans/WIN16-WPWIN-PLAN.md`: walls, QA tables, fix rounds and the UI
  round, in the form your plan takes.
- SPEC.md §124.34: one subsection a fix, each with its cost and its row.
- `tests/win16/wp*.c` with `tests/win16wp*.py`: fixtures that make a
  program's calls and rows that read their verdict.

## Hard rules

- **Nothing of the program or of Microsoft is committed:** no files, no
  screenshots, no glyphs. Fonts and icons are Wine's (LGPL) or our own art;
  Windows is measured, never copied. Screenshots of the program are PR
  uploads (step 9).
- **No fix names the program.** A fix tests behaviour, not a module name.
- **SPEC first** (§124.N, one subsection a fix), then code, then the
  fixture and its row.
- **Budgets:** WIN16's image + bss is at most 65,024 (`APP_MAX_SIZE`) on
  both arms. Part 3 (the library part) is nearly full, so put new code in
  part 9 (`W16SYS`/`SCONT`/`SLCALL`) or another on-demand part. Report the
  image, bss and part sizes of both arms after every merge.
- **Owner decisions:** a kernel constant, a resident byte, an ABI change,
  dropping an adapter. Ask once, with numbers.
- **Testing schedule** (CLAUDE.md *Testing*): host builds and one boot to
  look while building; the soak union and `test-full` once, at the end.
- Worktrees and run directories use short paths, never `/tmp` (a reboot
  wipes it, and a QMP socket path dies past ~104 bytes). Never `pkill`.
  Stop only the emulators this run started.

## 1. Intake

Use what the conversation already says. Ask the rest in one
`AskUserQuestion` call:

1. **Where is the program?** Its installer (floppy images, a folder, an
   ISO) *(recommended: the installer, so the reference is installed the way
   a user would)*, or an installed folder plus the `.INI` files it keeps in
   `C:\WINDOWS`.
2. **What must work?** The flows that make up "100% working". Offer a
   default list: start, type or use the main window, every top-level menu,
   File Open and Save, the program's main dialog, Exit with and without
   unsaved work.
3. **Which adapters?** *(recommended: VGA and EGA, the two QEMU shows as
   Windows 3.1 did)*. CGA works on QEMU too. Hercules needs 86Box.
4. **Anything known?** For example, it needs a printer selected, or a
   feature they don't need.

Record the kit's and the reference's paths in host memory or a session note.
Never commit them.

## 2. The branch and the plan skeleton

```
git fetch origin main
git worktree add -b feat/win16-<app> ../os8088-<short> origin/main
cd ../os8088-<short>
ln -s <main checkout>/win16ref win16ref    # add /win16ref to $(git rev-parse --git-common-dir)/info/exclude first
make && make mega                          # and the knob builds for other adapters, e.g.
make BUILD=build-ega VIDEO=ega mega        # (a private BUILD= each)
```

Reserve the next §124 number: check SPEC.md and every open PR's diff for
§124 headings. Create `docs/plans/WIN16-<APP>-PLAN.md` in WPWIN-PLAN's form:
what the program is (files, size, imports, mode); where it stands; one
table a round; open items. Open a draft PR once the first wall is fixed.

## 3. The reference: a finished Windows 3.1 with the program installed

```
W=.claude/skills/win16-reference/scripts/win16ref.py
A=.claude/skills/port-win16-app/scripts/w16app.py
python3 $A refcheck win16ref/w31/c-pristine.img       # must say: a finished Windows 3.1 install
```

If it refuses, build one (`WIN16REF=<short root> python3 $W install31`,
then `refcheck` again). If that fails too, read `log/w31/` for the step
that diverged and finish Setup by hand with `run`, `key`, `type` and `shot`.

Give the program its own machine, a copy of the pristine disk:

```
R=$PWD/build-ref-<short>                     # build-*/ is git-ignored; keep it short
mkdir -p $R/app && cp win16ref/w31/c-pristine.img $R/app/c.img && cp win16ref/dosboot.img $R/
cp $R/app/c.img $R/pristine.img
WIN16REF=$R python3 $W run app 'win /s'      # Windows 3.1, standard mode, as compared
```

- **Install** with the program's own installer, as a user would.
  - Floppy images: `W16RUN=$R python3 $A hmp change floppy0 <disk1.img> raw`,
    then File > Run `a:\setup` (or `a:\install`). Swap disks the same way.
  - A folder: `quit`, `WIN16REF=$R python3 $W copy app <files>` (into
    `C:\FIX`), then run its setup from there.
  - Screenshot each step with `W16RUN=$R python3 $A shot <name>`.
- **Set it up** as the user's flows need (a printer, a default directory),
  through the program's own dialogs. Then quit Windows and `quit` QEMU.
- **Harvest** before using the program:

  ```
  python3 $A harvest $R/pristine.img $R/app/c.img <kit>
  ```

  `<kit>` lives outside the repository. It gets `tree/` (the program's
  folders) and `windows/` (its `.INI` files, the WIN.INI sections it added,
  and `SYSTEM/` libraries). Read the list and the notes it prints. Delete
  scratch files and check that each WIN.INI section is the program's.
- **Other adapters:** copy `$R/app/c.img` to a second machine, run `SETUP`
  in `C:\WINDOWS` at the DOS prompt (it asks for disk 2), and check the
  program's display-dependent files (LESSONS: *same display DLL*).

## 4. Census

```
python3 tools/w16reach.py <kit>/tree/*/        # R rows: over 64 KB, protected mode only, missing modules
python3 $A lacks <kit>/tree                    # each import WIN16 lacks, and who imports it
python3 tools/os88ne.py <kit>/tree/<DIR>/<PROG>.EXE | less   # mode, CPU tier, resources
```

- **Protected-mode only (R3), or over WIN16's real-mode limits:** the
  kern_mega arm, compared with `win /s`.
- **Real-mode capable:** both arms. kern_big is the XT floor, compared with
  Windows 3.0 `win /r` (`win16ref/w30`) as WIN16's real mode imitates it.
- **A module no one provides (R4)** is a plan story, or an owner question
  if it is large (OLE, networks: SPEC.md 124.24's "not available" answers
  are the model).

Put the figures in the plan.

## 5. Push to the walls

```
python3 $A mkimg <kit> build-app/app.img --start '<DIR>\<PROG>.EXE'    # --arm big for real mode
W16RUN=$PWD/build-app python3 $A start build-app/app.img               # ~3 min to the desktop on QEMU
W16RUN=$PWD/build-app python3 $A shot first
```

Rebuild the image after every `make mega`: it carries the kernel and WIN16
from the build under test. Then loop:

1. **Run it until it stops.** A missing import ends the program with its
   name. A fault shows `<PROG> 0D at SEL:OFF`. A hang or a wrong screen is
   read with a trace build:

   ```
   make BUILD=build-tr KERN_MEGA=1 W16DEFS="-DW16_TRACE -DW16_NMISS=32 -DW16_TRN=128" build-tr/megak/apps/win16.o88
   python3 tools/w16trace.py --bin build-tr/megak/apps/win16.bin build-app/q.sock <PROG>.EXE
   ```

   (`-DW16_TRSTOP=n` freezes the ring at call n; SPEC.md 124.17.4.) Read
   code with `$A nedis FILE SEG LO HI`. For a value WIN16 computes,
   temporary port-E9 prints land in `build-app/e9.log`. Remove them before
   committing.
2. **Compare with the reference.** Do the same thing on Windows 3.1. If
   Windows does it, the fault is WIN16's. If Windows needs a setting, the
   kit is missing that state.
3. **Fix it generically.** SPEC subsection, code, fixture
   (`tests/win16/<x>.c`, listed in `WIN16FIX` in the Makefile, with a row in
   `tests/suite.py` modelled on `win16wpact`). Prove the row fails on the
   WIN16 before the fix. When Windows' answer is in doubt, run the fixture
   on the reference.
4. **Run the program again** (LESSONS: *accidental success*). Commit each
   wall with its SPEC number.

When several walls are known and touch different files, build them in
parallel with the `story-fanout` skill. Each wall is a story; the plan is
the brief.

## 6. Functional QA

When the program reaches its main window and the walls are down, run the
user's flows once on the merged head, on every adapter:

- Type with `typewait --region X0,Y0,X1,Y1` over a status field that
  changes per key. Move the mouse first: `$A mouse [--screen 640x350] move
  300 200`.
- Open each menu, each dialog on the list, open and save a file, and exit
  with and without unsaved work.
- Write a QA table in the plan: what was done, what was seen, what was
  expected, the adapter, the owner (WIN16, the kernel, or the frame). Then
  run one fix round (step 5's loop) and re-run only the failed cases.

## 7. UI parity with Windows 3.1

Write ONE capture script (keys, waits, typed text) and run it on both
machines, with `W16RUN=$R` for the reference and `W16RUN=$PWD/build-app` for
ours. The reference's socket is `$R/q.sock`, so every `$A` command drives
either machine. Then compose each pair:

```
python3 $A compose $R/shots/menu-file.png build-app/shots/menu-file.png <out>/vga-menu-file.png \
        --right 'os8088 WIN16 on kern_mega (QEMU)'
```

List every difference inside the frame as a U item, then fix, re-capture
and re-compose. Check these in order:

1. window and child placement (maximized, MDI);
2. title text;
3. fonts: face, weight and pitch per element;
4. menus: widths, shortcut alignment, highlight colour, help line;
5. dialog grounds (`WM_CTLCOLOR`), buttons, list boxes and scroll bars;
6. icons;
7. the status bar.

Crop and zoom with `tools/shot.py` to check a few-pixel difference.
Frame differences (title bar, the top bar's offset, a splash's title) are
reported, not fixed.

## 8. The final pass, once

1. `make win16fixtures`, `python3 $W samples`, `make build/win16/DOS.O88`,
   and `make mega` with the knob builds.
2. Soak every WIN16 row (`grep -o 'Row("win16[a-z0-9]*' tests/suite.py`).
   A WIN16 change reaches every program, so run all of them, plus the rows
   the program's fixes added:
   `python3 tools/os88test.py soak -k <row> ...`. The kern_mega rows that
   need Bochs run in Docker; ask before starting Docker. A SKIP is a
   failure until explained.
3. Fix the failures and re-run only those rows. Then run `make test-full`
   alone, `make budget-check`, and `tools/kernsize.py` if the kernel
   changed.
4. Update `tools/guide/manuals/WIN16_O88.md` for anything a user sees
   differently, and stamp it.
5. Sweep for orphan emulators (CLAUDE.md).

## 9. The PR

Push. Upload the side-by-side images to the PR **as attachments, never
committed**. Open the PR in Chrome, find the comment box's file input, and
upload the PNGs. Read the `user-attachments` links out of the textarea,
then clear it without posting. Put them in the body, one pair a flow and
adapter, labelled "Windows 3.1 (real, QEMU)" and "os8088 WIN16 (QEMU)".

The body covers:

- what works, with screenshots;
- what changed, as a table of fixes with their SPEC numbers;
- the census;
- what still differs, and who owns each difference;
- rows and results, including every skip and every row not run;
- sizes for both arms and every part;
- owner questions.

End it with the attribution line. Report to the user honestly, failures
included. Merge only when the user says so.
