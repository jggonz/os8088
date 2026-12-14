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

## Where it stands (2026-12-10, paused)

On `kern_mega` under QEMU, after the second round, WordPerfect gets this far:

- WPWIN.EXE, WPWINFIL.EXE, WPCDLL.EXE and every shared-code library load and run.
- The main frame opens with its full menu bar.
- WordPerfect creates its document window.

It then shows its own *Not enough memory to perform the requested operation*
(wall 12, below). It never reaches the editor.

### Second round (SPEC §124.34)

| Story | What changed | SPEC |
|---|---|---|
| Map room | WIN16's own blocks and module records moved to a store outside the map. A library DGROUP grows by moving. Six arenas sized in eighths. Discardable code also lives in the store. | 124.34.1, 124.34.4.11 |
| Libraries | `W16_NLIB` raised from 8 to 16. `GetModuleFileName` answers another task's file. | 124.34.1.3-4 |
| Missing imports | 15 GDI functions, the by-name `SELECTOBJECT`, and 17 USER, KEYBOARD, KERNEL and spooler functions. | 124.34.2-3 |
| Focus | A window another task shows takes the focus. Keys reach a modal box. | 124.34.5 |
| Walls 1-10 | The `#32768` popup window. OBM bitmaps. Class names over 16 characters. `SetHandleCount`. Hidden top-level windows get their os8088 window at first show. A `WH_MSGFILTER` chain per task. GDI tables of 52 objects and 42 bitmaps on kern_mega, with `W16_NMISS` 32 there. `LoadMenuIndirect` reads the program's selector. A 32 KB USER heap in the store. A `WM_MDISETMENU` handler that wrote into WIN16's own code. A menu item's 08h byte starts its shortcut column. | 124.34.4.1-10, 124.34.4.12 |

### Open (next round)

- **Wall 12: no printer selected.** WordPerfect fills its font table from the
  selected printer's `.PRS` file. The kit's `WP{WP}.SET` selects none, so the
  table handle stays FFFFh and WordPerfect reports *Not enough memory*. Every
  API call before that succeeds. The fix belongs in the kit, not WIN16: select
  `STANDARD.PRS` with WordPerfect's own Select Printer, for example on the
  Windows 3.1 reference machine, and copy the `.SET` file back. The owner
  decides.
- **The MessageBox that wall 12 shows** draws its icon but no text and no OK
  button. It is system-modal (`MB_SYSTEMMODAL | MB_ICONHAND`) and appears
  while a `WH_MSGFILTER` hook is set.
- **Window drag.** Dragging WordPerfect's main window aside leaves the
  uncovered area unpainted. Not yet investigated.
- **Store blocks at program end.** `w16_freeprog` leaves library record and
  thunk blocks in the store after the last program ends.
- **W16_NMISS.** It is 32 on kern_mega, to pay for the larger GDI tables.
  Moving `w16_mtxt` out of bss would bring it back to 64.
- **Not run yet:** the new rows `win16wpgdi`, `win16wpusr` and `win16wptask`;
  the soak union; `make test-full`.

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
