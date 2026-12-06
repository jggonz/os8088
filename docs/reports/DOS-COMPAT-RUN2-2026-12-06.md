# DOS compatibility run 2 — 2026-12-06

**Taken on `38f941c37`** (`claude/dos-compat-run2-68zkx2`, merged into
`claude/dos-app-compat-3faof8`), under MartyPC, against **IBM DOS 3.30**
booted off a real floppy under the same emulator, same disk, same machine
(docs/DOS-DEBUGGING.md is the method).

This is a MEASUREMENT and true of that tree only. A later tree wants a new
file, not an edit to this one.

**This file was written after the run, by the session that merged it.** The
session that took the run ended before it committed its report, and SPEC.md
96.7.4 already cited this path. What follows is what that session's commits
record, and nothing more: the per-program table it worked from is not
recoverable. The software is the owner's own collection and is not in this
repository; what is reproducible from here is each finding's probe under
`tests/dostrap/`, every one of which runs unchanged under both DOSes.

---

## Fixed in the run

| finding | the program that showed it | fix | row |
|---|---|---|---|
| `AH=0Ah` (buffered line input) was `.bad`: the count stayed 0, so every line read as empty | Infocom's Zork I answered *"I beg your pardon?"* forever | `.bufin`, DOS's editor less the template keys (SPEC.md 96.7.4) | `doslinein` |
| an extended key's scan was dropped, so the second read of `getch() == 0 ? getch()` blocked for a new key | any program reading arrow keys through `AH=06h/07h/08h` | `dos_kpend`, the owed scan (96.7.4) | `doslinein` |
| `AH=3Fh` on handle 0 answered end of file at once | `gets()`, `scanf()`, Turbo Pascal's `Readln` | stdin reads a cooked line (96.7.4.1) | `doslinein` |
| `e_maxalloc` was ignored and every `.EXE` got the whole arena, so `AH=48h` found nothing free | IBM DOS 3.30's `SORT.EXE` (MINALLOC = MAXALLOC = 1, then 48h for 64KB): *"Insufficient memory"* with 467KB in the window | the block is what the header asks for (96.8.4) | `dosmaxal` |

The run's first session, before it, had fixed Lotus 1-2-3 Release 2's
direction flag (96.7.2.3, row `dosdf`) and made `os88dosdbg.py ref
--flush-disk` write B: back.

## Found and left open by the run

| gap | who hits it | state |
|---|---|---|
| `AH=65h AL=06h` (get the collating table) is not served | `SORT.EXE`, which after 96.8.4 runs past its `48h` and stops here | **open** - every `AH` above 62h but 68h and 6Ah is `.bad` |
| `AH=45h`/`46h` (duplicate a handle) were `.bad` | dBase, WordPerfect and C runtimes' `commit()`, which duplicate a handle and close the copy to flush the file | **fixed after the run**, SPEC.md 96.11.13, row `dosdup` |

`AH=45h`/`46h` was fixed without a program in hand that hits it: the
duplicate-and-close commit is the documented idiom and the probe
(`tests/dostrap/dupfh.asm`) was measured against IBM DOS 3.30 first - ten OK
lines on both DOSes, the handle numbers included.
