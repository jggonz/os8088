# WordPerfect 5.2 for Windows under WIN16 (kern_mega)

Status: **open**. Draft PR `feat/win16-wpwin52` carries the first round.
Contract: SPEC.md §124.

WordPerfect 5.2 for Windows (WordPerfect Corporation, 1993) is a
protected-mode-only Windows 3.1 program. Only WIN16's `kern_mega` arm can run
it. It ships as `WPWIN.EXE`, a 154 KB `WPWINFIL.EXE`, and six shared-code
libraries, `WPCSHAR1.DLL` to `WPCSHAR6.DLL`, plus `WPCML.DLL` and the helper
task `WPCDLL.EXE`. Its program and libraries bind about 410 imports and have
12,700 entry ordinals. No WordPerfect file is in this repository. Testing
needs the user's own copy.

## Where it stands (2026-12-07)

On `kern_mega` under QEMU, WordPerfect now gets this far:

- `WPWIN.EXE` starts `WPWINFIL.EXE`.
- All six shared-code libraries and `WPCML.DLL` load.
- `WPCDLL.EXE` starts and registers itself.
- WordPerfect's frame window opens.

WordPerfect then stops with its own *Not enough local memory* message. It
never reaches the editor.

### Fixed in the first round

Each fix applies to any program that does the same thing.

| Wall | Fix | SPEC |
|---|---|---|
| `WPWIN.EXE` changes into its shared-code folder and then loads `WPCSHAR1.DLL` by bare name, which WIN16 never looked for there | `LoadLibrary` of a bare name tries the caller's current folder last (`w16l_cwdlib`) | 124.23.1.1 |
| `WPWINFIL.EXE`'s tables and relocation records total 154 KB, past the 64 KB table claim | On `kern_mega`, discardable segments' records stay in the file and are read again at check and load time (`W16_RTDEF`, `w16l_drecs`) | 124.20.1 |
| About 410 imports in one instance, past the 384 bind slots | `W16_NBIND` 448 on `kern_mega`, paid for by `W16_MTXT` 16 | 124.19.1 |
| `WPCSHAR5.DLL` starts `WPCDLL.EXE` and needs its window to exist as soon as `WinExec` returns | `WinExec` and `LoadModule` give the new task a directed yield (`w16t_xrun`) | 124.28.5 |
| *Not enough memory for its code*: 100 KB of thunks filled the 1,012 KB map | Thunks go to a store outside the map (`w16l_tnew`) | 124.31.3, 124.26.4 |
| Reading a failure many thousand calls in | Trace knobs `W16_TRSTOP` and an overridable `W16_NMISS` | 124.17.4 |

## The wall: one 1,012 KB map (§124.31.3)

At the failure, `LocalAlloc(0x100)` in `WPCSHAR1.DLL`'s DGROUP fails three
times. `w16s_lgrow` asks `GlobalReAlloc` to grow the library's DGROUP, and
the global heap has no room: on `kern_mega`, every block WIN16 sub-allocates
must fit inside the map's 1,012 KB of virtual paragraphs. A heap dump at the
failure, taken with debugging code that is not in this PR, shows:

- arena 1: 64 KB of data;
- arena 2: about 448 KB of data and 54 KB of code;
- arena 3: 44 KB of code and 106 KB of data;
- 24 KB free in all.

What fills the map besides WordPerfect itself:

- module blocks, about 60 KB in all now that thunks are out;
- WIN16's parts kept with `w16_pkeep`, about 86 KB (loader 18, system
  library 40, task 19, floating point 8, rare 1);
- one hosted DOS block per task, about 32 KB each, three of them.

Each program DGROUP is also laid out at the full 64 KB, `w16_dgfull`.
Forcing it smaller as an experiment (`W16_XDG0`) made local heaps fail
sooner, so it was dropped.

## Next stories

1. **Move WIN16's own blocks out of the map** on `kern_mega`, as the thunk
   store did:
   - the parts kept with `w16_pkeep`;
   - module blocks, whose tables need only a selector, not paragraph
     arithmetic;
   - the per-task DOS blocks.

   Done: WordPerfect's DGROUP grows and the *Not enough local memory*
   message no longer appears. Verify with a heap dump, and with Mozart and
   Visual Basic 3 programs, the existing `kern_mega` WIN16 rows.
2. **Grow a library DGROUP by moving it.** A library's DGROUP is a FIXED
   block, so `GlobalReAlloc` from `w16s_lgrow` never moves it. Passing
   `GMEM_MOVEABLE` when the handle descriptor follows the block was tried.
   It had no measurable effect while the heap was full, so it is not in this
   PR. Retry it after story 1.
3. **The 25 missing imports** WordPerfect binds to missing-import stubs. List
   them with `tools/w16trace.py` and implement those it calls before the
   editor appears.
4. **`W16_NLIB` = 8.** WordPerfect loads 7 libraries. A printer driver or
   any other DLL it loads at run time would hit the limit.
5. **Reach the editor** and take screenshots of WordPerfect running in WIN16
   on VGA, EGA and Hercules.

## Measuring

- Build a trace build:

  ```
  make BUILD=build-tr KERN_MEGA=1 W16DEFS="-DW16_TRACE -DW16_NMISS=32 -DW16_TRN=128" build-tr/megak/apps/win16.o88
  ```

- Add `-DW16_TRSTOP=n` to freeze the trace ring at the program's call *n*.
- Read the ring with `W16_DEFINES="W16_NMISS=32 W16_TRN=128" tools/w16trace.py`.
