# Bringing a Windows program up on WIN16: lessons

Each entry is a trap that fired while WordPerfect 5.2 for Windows was brought
up on WIN16 (PR #464, `docs/plans/WIN16-WPWIN-PLAN.md`, SPEC.md §124.34), or
in the WIN16 rounds before it. Each says what happened and the rule that
prevents it. Read all of it before step 1.

## The reference

### The "Windows 3.1" machine was Windows 3.0

Every "Windows" screenshot of the first three WordPerfect rounds came from
`win16ref/wpw`. It turned out to hold Windows 3.0's USER, GDI and WIN.COM.
The shared `win16ref/w31` was no better: `install31` replays Setup's keys on
fixed waits, Setup lost its place at a disk prompt, and the disk was left
with no `WIN.COM` and `shell=setup.exe`. The UI round had to start over.

**Rule:** run `w16app.py refcheck` on every reference disk before the first
comparison. Only a finished 3.1 install passes. Inside a program, 3.0 and 3.1
can differ in small ways (WordPerfect's title lost *- unmodified*, and 3.0
showed no menu help line), so a 3.0 reference misleads quietly.

### Both machines must run the same files, with the same settings

WordPerfect would not reach its editor until a printer was selected. The
printer was chosen with WordPerfect's own Select Printer on the reference
(STANDARD.PRS), and that state was copied to WIN16. Real Windows 3.1 also
runs WordPerfect with no printer at all. That proved the printer was NOT
the cause of wall 12, which was a missing `WM_NCCREATE`.

**Rule:** install the program on the reference with its own installer, set
it up there, then `harvest` the same files into the kit. When WIN16 fails
where Windows does not, make the reference match the failing setup first,
so the comparison rules causes in or out.

### `harvest` after the first run picks up the program's scratch files

Harvesting after WordPerfect had run once carried its temporary
`WP}WP{TD.1` folder and an empty `WPWP.INI` into the kit.

**Rule:** harvest straight after install and set-up, before using the
program. Read the file list and delete scratch files from the kit.

### The EGA reference runs the same display DLL as ours

WordPerfect's installer chose a display DLL for the VGA it saw (`WPWPVGA.DLL`).
The EGA reference runs that DLL under the EGA name, and so does our EGA
build. Otherwise the comparison measures two different DLLs, not two
Windows layers.

**Rule:** after `SETUP` changes the reference's display, check which of the
program's files depend on the display, and use the same one on both machines.

## Pushing to walls

### A missing import does not refuse the load

WIN16 binds a missing import to a stub. The program runs until it calls
it, then ends, showing the import's name. `lacks` lists what the program
*could* reach. Which ones it actually calls shows only by running it.

**Rule:** implement the imports the program calls, starting with those it
calls before its first window. Do not implement a list. Every new function
goes in SPEC first, then into a fixture that calls it.

### A crash's SEG:OFF is in the program's own code

`WPWIN 0D at 10C4:882C` (U10) was a #GP in WordPerfect's code. The cause was
in WIN16: a discarded segment's resource block had been read through the
wrong task's table.

**Rule:** find the segment: its size must cover the offset, and its bytes
there must decode to an instruction that can fault. Read each candidate
with `w16app.py nedis FILE SEG LO HI`, which names every relocation. Then ask which WIN16 answer put the bad value
there. A trace build (`-DW16_TRACE`, `tools/w16trace.py`) gives the last
calls the program made.

### The fault is generic; the fix must be too

Every WordPerfect wall was something any program could do: `WM_NCCREATE`
before `WM_CREATE`, PeekMessage's filter, a disabled owner activated after
a box, `GWW_HINSTANCE`.

**Rule:** a fix never tests the program's name, module or file. Write a
fixture in `tests/win16/` that makes the same calls in the same order,
with a row that reads its verdict. Run the fixture on the Windows 3.1
reference too (`win16ref.py copy`, then `run '... c:\fix\NAME'`) when
Windows' answer is in doubt. WPACT was checked this way: 3.1 said WPACT OK.
The row must fail against the WIN16 from before the fix.

### A wall can hide behind an accidental success

Before the font fix, WordPerfect drew its document in Courier only because
`CreateFont` fell through with whatever AX held. Fixing that made the
document fall back to the System font. The real gap was `EnumFonts`, which
listed only System. WordPerfect enumerates the faces before choosing.

**Rule:** after every WIN16 fix, run the program again, not only the rows.
If something that worked changes, find out why it worked before.

### A WIN16 helper that clobbers a register breaks other programs

The font round's `w16g_lfill` popped DI and DX in the wrong order. The
`CreateFont` fall-through answered a stray handle. WordPerfect looked fine.
Write 3.0 said "Low on memory" and could not save, and Paintbrush drew in
grey and saved 24-bit files. Only `win16write` and `win16pbrush` caught it,
in the final soak, and a bisect took hours because the experiments did not
start from clean bases.

**Rule:** a WIN16 helper preserves every register except its documented
outputs (CLAUDE.md). After any GDI, font or USER change, run the rows of
Microsoft's own programs as well as the new program's rows. Bisect from
clean worktrees, one change at a time.

### Kernel limits are the owner's decision

WordPerfect needed more LDT entries than kern_mega had. Raising
`MEGA_LDT_BASE` cost extended memory on every kern_mega machine and
invalidated older hibernate images. The owner chose 2048.

**Rule:** a kernel constant, a resident byte or an ABI change goes to the
owner as one question with its costs. WIN16's own tables (`W16_NBIND`,
`W16_NLIB`, GDI tables) are WIN16's to size, within its budget.

## The UI round

### os8088's frame stays; everything inside it is compared

WIN16 programs run in os8088 windows. A splash with no title bar keeps one,
because os8088 has no window without one. Dialogs that a program places in
screen coordinates land under os8088's top bar. Everything inside the frame
is held to Windows 3.1: the title's text, menus, fonts, dialog grounds,
controls and icons.

**Rule:** list each difference as a U item with its owner (WIN16 or the
frame). Report a frame difference as such; do not fix it in WIN16.

### A program changes its look by screen size

On a 350-row screen WordPerfect turns its grey 3D look off
(`NUMCOLORS > 2` and `SM_CYSCREEN > 350`). Its buttons are white on EGA and
grey on VGA, on Windows too. It also picks bitmaps by `LOGPIXELSY`.

**Rule:** capture the reference on every adapter you compare. Never infer
EGA from VGA. A difference in only one adapter usually means a system
metric differs.

### Pixel-exact comparison needs the same script on both machines

Menus, dialogs and typed text were compared from captures made the same way
on both machines: same keys, same waits, same typed line.

**Rule:** write one capture script and point it at either machine with
`W16RUN` (the reference's root is its run directory, because its socket is
`<root>/q.sock`). Compose pairs with `w16app.py compose`. Crop and zoom a
small difference before calling it fixed.

### Typing in a test

- Until the mouse has moved once, the kernel's keyboard-mouse takes Space as
  a button. The first EGA shots lost every space. Move the mouse first.
- Keys sent faster than the program takes them are lost beyond the BIOS's
  15-key ring. `typewait` sends one key and waits for a screen region (the
  status bar's position field) to change.
- QEMU drops a key name it does not know without a word: `=` is `equal`, `:`
  is `shift-semicolon`.

## The final pass

### Rows that need Microsoft's programs skip without them

A worktree has no `win16ref/` and no samples in `build/win16/`. The rows
that run Microsoft's programs then SKIP, and `win16megatrap` skipped three
legs that way. That hid two kern_mega faults for a round.

**Rule:** symlink `win16ref` into every worktree (add `/win16ref` to the
repository's `info/exclude` first), run `win16ref.py samples` and
`make win16fixtures`, and refresh DOS.O88 (`make build/win16/DOS.O88`)
before the soak. Treat a SKIP as a failure until you know why it skipped.

### The kern_mega rows run on Bochs, in Docker

QEMU accepts code that faults on a real 286 or 386. The kern_mega WIN16
rows use the `os8088-bochs` image. On this host, starting Docker Desktop
also restarts the user's other containers.

**Rule:** ask before starting Docker. If the Bochs rows cannot run, say so
in the PR and in the report, naming each row.

### `test-full` fails on what the round made stale

The first `test-full` failed `image` on stale `megasetup` images and
`guidelock-full` on the WIN16 manual, whose Fonts paragraph was out of date.

**Rule:** when a user-visible behaviour changes, update
`tools/guide/manuals/WIN16_O88.md` and stamp it. Rebuild the images before
`test-full`.

## Evidence and privacy

### Nothing of the program, or of Microsoft, is committed

The program's files, its screenshots and Microsoft's binaries stay outside
git. Fonts and icons are Wine's (LGPL) or our own art. Windows' glyphs are
measured, never copied.

**Rule:** screenshots of the program go on the PR as GitHub uploads (drop
them into the PR's comment box in Chrome, copy the links, then clear the box
without posting). Committed screenshots show only our own fixtures.

### Removing a worktree with `--force` lost a sub-agent's work

**Rule:** run `git status` in a worktree before removing it, and never
`--force` one that has changes.
