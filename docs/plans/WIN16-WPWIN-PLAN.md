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

## Where it stands (2026-12-15)

On `kern_mega` under QEMU (16 MB, 486), the release build runs WordPerfect
end to end:

- The editor opens. Its status bar reads *Font: Courier 10 Pitch, Pg 1 Ln 1".
- Typing works.
- Every menu item is enabled.
- File > Open shows the Open File dialog and opens README.WP through
  WordPerfect's own ASCII-convert prompt.
- File > Exit returns cleanly to the desktop. Alt+F4 reaches Exit, and
  Cancel at "Save changes?" returns to typing.
- Keys typed slowly while WordPerfect redraws all arrive, and the status bar
  follows the caret.

### Third round (2026-12-14)

| Story | What changed | SPEC |
|---|---|---|
| Printer | The kit selects WordPerfect's `STANDARD.PRS`, chosen with WordPerfect's own Select Printer on the Windows 3.1 reference machine. This is a kit change; nothing enters the repository. | - |
| Wall 12 | WordPerfect creates its document in `WM_NCCREATE`, and that also builds its font table. WIN16 never sent `WM_NCCREATE`; `CreateWindow` now sends it before `WM_CREATE`. Real Windows 3.1 runs WordPerfect even with no printer, so the printer was not the cause. | 124.34.4.13 |
| Menus | A per-task export-entry table (`w16_fend`). A MULTIDATA program's exports load its own DGROUP. `GWW_HINSTANCE` answers `CreateWindow`'s `hInstance`. | 124.34.4.14-15 |
| File > Open | A library import by segment and offset alone takes the thunk instead of refusing. | 124.34.4.16 |
| LDT | kern_mega's `MEGA_LDT_BASE` was raised from 512 to 2048 (owner's decision, D14). The LDT tables use 12 KB more extended memory: 24 KB on a 1 MB-extended 386SX. A 16 MB guest has 3,520 entries, and about 1,470 are free with WordPerfect at File > Open. A hibernate image saved by an older kern_mega is refused on resume, because the table size differs. | 124.34.4.17 |
| MessageBox | A system-modal box stays in front of every task's windows, and clicks on other windows are dropped while it is up. A wrapped static measures its lines the way it wraps them. This was the "empty" box: it was drawn whole, under WordPerfect's frame. The window-drag repaint had the same cause. | 124.34.6 |
| Store | The store is empty after the last program ends. The missing-import names live in the store, so `W16_NMISS` is 64 on kern_mega again. | 124.34.1.7-8 |

### QA run (2026-12-15, merged head 6eaa0ff95, QEMU 16 MB 486, VGA)

The release build of the feature head was run on the kit image. The editor,
typing, every File menu item, File > Open of README.WP through the
ASCII-convert prompt, and File > Exit (No to save) to the desktop all passed,
and `e9.log` stayed clean. Screenshots are kept outside git.

| # | What was done | Seen | Expected | Owner |
|---|---|---|---|---|
| Q1 | Typed 12 keys 0.7 s apart while WordPerfect redrew | The last 3 appeared only when the next input event (a mouse move) came | Each key reaches WordPerfect without another event | WIN16: input wake |
| Q2 | Typed to the end of a line | The status bar stays at "Pos 1.5"" | The position follows the caret | WIN16: likely WordPerfect's idle-time updates |
| Q3 | Typed Space before the mouse had moved | The space was lost (the kernel's keyboard-mouse took it as a button) | A space in the text | Kernel |
| Q4 | File > Open | The Filename field's selected text ("*.*") is a solid black block | Inverted text | WIN16: edit control |
| Q5 | File > Open | The Files and Directories list boxes each draw a second scroll bar or frame beside their own | One scroll bar each | WIN16: list box |
| Q6 | Opened README.WP | Long lines paint over the document's vertical scroll bar | Text clipped before the scroll bar | WIN16: clipping |
| Q7 | Pressed Alt+F4 | WordPerfect opened File Open (F4) | Exit (WM_SYSKEYDOWN VK_F4 with Alt) | WIN16: key translation |
| Q8 | 25 keys in a burst while WordPerfect computes | 15 arrive; the BIOS ring is not drained | Every key | Kernel (scheduler or int 16h) |
| Q9 | Typed, then File > Exit, Cancel at the save prompt, then Enter | Every later key is swallowed; WPWINFIL spins in its coroutine dispatcher (unfiltered PeekMessage, GetActiveWindow, GetWindowText) | Typing continues | WIN16: likely the active window after a cancelled box (found by push in the fix round) |

### Fix round (2026-12-15)

| # | Outcome | SPEC | Row |
|---|---|---|---|
| Q1, Q2 | **Fixed.** WIN16 ignored PeekMessage's filters. WordPerfect asks whether a WM_KEYDOWN for its window is waiting (PM_NOREMOVE), and the WM_CHAR and WM_KEYUP each key leaves counted as another key, so it put off its status bar and its last keys. A filtered peek now answers the first message that passes the filter, and PM_REMOVE takes that one. | 124.34.4.19 | `win16wpkey` |
| Q3 | **Open: kernel.** Testing only; move the mouse first. | - | - |
| Q4 | **Fixed.** The selection was right; the dialog fonts drew `*` as a solid block. The glyph is redrawn in `dlg13`, `dlg10` and `dlg08`, which other packages' art tools also read. | 124.34.7 | - |
| Q5 | **Fixed.** A list box's `WS_VSCROLL` is its own bar, not a non-client one. | 124.34.7 | `win16wpctl` |
| Q6 | **Not a fault.** A zoomed look shows the text clipped at the bar. | - | - |
| Q7 | **Fixed.** Two causes, each enough alone: the shift state was read after Alt was let go (the folded key now keeps the modifier of its own BIOS code), and GetKeyState now answers the modifiers of the key message last handed over. | 124.34.4.18 | `win16wpkey` |
| Q8 | **Open: kernel.** | - | - |
| Q9 | **Fixed.** WordPerfect disables its frame before its "Save changes?" box, so the box found no owner to enable and activated nothing when it ended; the focus was left at 0. A modal box that ends now activates its owner's top-level window even when it is disabled. Measured against Windows 3.1 with WPACT: 3.1 and the fixed WIN16 both say WPACT OK, the old WIN16 fails `foc2 foc4`. | 124.34.4.20 | `win16wpact` |

The final pass found five failing rows. None was a round-3 regression in
WordPerfect's paths:

- `win16lheap` broke in round 2. The focus merge grew part 9, which shares
  real mode's first 32 KB arena with the fixture's locked block, so the block
  could no longer grow to 60 entries. Real-mode Windows 3.1 also grows a
  locked block only into the room that follows it, so the fixture now asks
  real mode for 30 and keeps 60 on kern_mega (124.25.19). An 8 KB larger
  arena was measured and rejected.
- `win16np` had not discarded anything since D8 (code lives in the store,
  which a 16 MB machine never fills). The row now runs a 2 MB machine: 53
  loads, 47 drops.
- `win16wptask` had never passed: the row read the current task, which was
  WPTASKB. It reads WPTASK's parked context now.
- `win16wpact` could press Enter on a box that was closing; it waits for the
  final text.
- `win16megatrap`'s Program Manager, Solitaire and File Manager legs had
  been skipped wherever `win16ref/` was missing, so two round-2 kern_mega
  faults went unseen. `4a5763865`, the store holding WIN16's own blocks, made
  arenas empty mid-run, and the ES that `w16_gfreeblk` and `w16_gfreeh` saved
  could name a freed selector. It now pops as 0, as Windows 3.1 does. Wall 11
  (`44c7c7be6`) put program code in the store, and `w16l_sbes` read only the
  segment being filled through its selector, so `w16_prolog1` read the wrong
  memory and closed Program Manager. Both are fixed (124.34.4.21), at +18
  image bytes.

### Open

- **Fast typing.** Keys typed faster than WordPerfect consumes them while it
  computes are lost beyond the BIOS's 15-key ring. The kernel does not drain
  `int 16h` while a WIN16 program runs. The fix belongs in the kernel or the
  scheduler, not WIN16. WIN16's own queue, 16 keys, is a second limit, and
  `w16_onkey` ignores `w16_post`'s carry.
- **Selectors.** WIN16 keeps a descriptor for each block header and each
  interior paragraph it has touched: 173 + 197 at the editor. Releasing them
  would leave more room than the raised LDT floor alone.
- **System-modal template dialogs.** A template dialog with `DS_SYSMODAL`
  stays in front, but clicks on other windows are not dropped. Only
  MessageBox sets the flag.
- **Keyboard-mouse.** Until a PS/2 mouse has moved, the kernel's
  keyboard-mouse takes Space as a button. This affects testing only.

### UI parity round (2026-12-16)

The owner asked for WordPerfect on WIN16 to look exactly like WordPerfect on
Windows 3.1, with the comparison shown on the PR. The reference is
`win16ref/wpw/c.img` (Windows 3.1, VGA, `win /s`, WordPerfect started from
`C:\WPWIN`, the kit's `WP{WP}.SET` with STANDARD.PRS). Ours is kern_mega on
QEMU, VGA, at `3ef4a1b02`. The os8088 window frame (title bar, close and
minimize boxes) stays os8088's, as it is for every WIN16 program. Everything
inside it, and the title's text, is compared with Windows.

| # | Windows 3.1 | WIN16 today | Owner |
|---|---|---|---|
| U1 | The frame opens maximized | A 470 x 350 window at (160, 104) | mdi, **S** (124.34.8) |
| U2 | The document child is maximized: the title reads *WordPerfect - [Document1 - unmodified]*, the child's control box sits at the left of the menu bar and its restore button at the right, and the menu bar is one row | Title *WordPerfect*, no child controls in the bar. The bar wraps to two rows, and the document's scroll bar floats inside the client area | mdi, **S** (124.34.8) |
| U3 | The splash is a bare popup, centred | It has an os8088 frame and sits at the top left | mdi, **I**: Windows' place and size; os8088 cannot give a program a window without a title bar, so its title bar stays |
| U4 | Document text is drawn in Courier, a fixed-pitch face, at regular weight | The bold System font | font, **S** (124.34.9) |
| U5 | The status bar's values, and list box items in dialogs, use MS Sans Serif at regular weight. *Font:* is bold | Everything is bold | font, **S** (124.34.9). Dialog list boxes are bold on Windows too: the Files list now takes the dialog face |
| U6 | Menu shortcuts after WordPerfect's 08h byte are right-aligned | Left-aligned in a column | menu, **S** (124.34.10) |
| U7 | Selecting a menu item shows its help line in the status bar (`WM_MENUSELECT`) | The status bar does not change | menu, menu2, **I** for a menu title (124.34.10.1). An item's own prompt needs popups that are windows (WordPerfect hit-tests #32768 windows): open |
| U8 | WordPerfect's dialogs (Open File, *Save changes?*) have a grey ground | White | dlg2, **S** (124.34.11) |
| U9 | Open File has an *Options* button with a drop-down arrow | No *Options* button | dlg2, menu2, **I** (124.34.11, 124.34.10.3: the hook chain fault Options exposed) |
| U10 | Opening the Tools menu after the Layout menu works | `WPWIN 0D at 10C4:882C`: WordPerfect is closed | crash, **I** (124.34.4.22). Speller then reports "Unable to locate Speller": an IPC difference, open |

Screenshots of both machines are in `~/Repos/wpwin-logs/ui/` (outside git).

**The reference was Windows 3.0.** `win16ref/wpw` (every `w31-*` shot above)
has Windows 3.0's USER, GDI and WIN.COM, and the shared `win16ref/w31` is an
unfinished 3.1 install (Setup lost step with its disk prompts: no WIN.COM,
`shell=setup.exe`). The QA pass below is against a complete Windows 3.1
(Express Setup, no printer) with WordPerfect's directories and INI files
copied on, VGA and EGA (`ega.drv`, the EGA "B" fonts; WordPerfect installed
only its VGA display DLL, so the EGA machine runs `WPWPVGA.DLL` under the
EGA name, as ours does). Inside WordPerfect, 3.0 and 3.1 differ only in the
title's *- unmodified* and in 3.1 showing the help line.

#### QA against Windows 3.1 (2026-12-16, merged head)

| # | Seen on ours | Windows 3.1 | Adapter | Status |
|---|---|---|---|---|
| Q1 | The help line is drawn on a white box | On the status bar's grey | VGA, EGA | Fixed (124.34.10.6, an approximation: a BeginPaint inside a GetDC on one window keeps the GetDC's state). On EGA our bar is grey where Windows' is white: WordPerfect's own 350-row rule, with Q6 |
| Q3 | A popup with right-aligned shortcuts is as wide as its widest label plus its widest shortcut (Tools 256 px, Edit 240) | As wide as its widest whole item (174, 199) | all | Fixed (124.34.10.4): File 185, Tools 173, Edit 198, as Windows 3.1 |
| Q4 | The Files list's scroll bar has no thumb | A thumb | all | Fixed (124.34.11.1). The track stays white where Windows 3.1's is light grey (`COLOR_SCROLLBAR` is pinned at Windows 3.0's) |
| Q5 | WordPerfect's *Save changes* icon is blue | Green | VGA | Fixed (124.34.11.2) |
| Q6 | WordPerfect's buttons have grey faces | White: on a screen 350 rows high WordPerfect turns its grey look off (NUMCOLORS > 2 and SM_CYSCREEN > 350) | EGA | Fixed (124.34.11.3): a button's face is its dialog's `CTLCOLOR_BTN` answer |
| Q7 | The dialog face is larger and bolder | Windows' EGA strikes | EGA | Fixed (124.34.9.1): `e` and `s` refit; the rest measured equal |
| Q8 | The highlighted menu item is black | Dark blue (COLOR_HIGHLIGHT) | colour | Fixed (124.34.10.5); CGA keeps white on black |
| Q10 | Write could not save ("Low on memory") and Paintbrush drew in grey, at this round's head (`win16write`, `win16pbrush`) | - | all | Fixed (124.34.9.2): two defects of the font round, the mapper's fall-through and `w16g_lfill`'s pop order |
| Q11 | With those fixed, WordPerfect drew its document in the System font | Courier | all | Fixed (124.34.9.2): `EnumFonts` lists System, MS Sans Serif and Courier |
| - | Menu greying, the editor, Courier, Open File's layout, the *Save changes* box's size, the maximized frame and document | Match | VGA | Seen |

Open after the round: the Options drop-down arrow is WordPerfect's 9 x 5 bitmap where Windows 3.1 draws the 7 x 4 one (WordPerfect picks by `LOGPIXELSY`; ours answers 96, so the cause needs a trace). WordPerfect places dialogs in screen coordinates, so under os8088's top bar the EGA Open File covers its menu bar. A menu item's own help line needs popups that are windows (U7). Menu titles sit 1-3 px off (the System font's widths).

### Second round (SPEC §124.34)

| Story | What changed | SPEC |
|---|---|---|
| Map room | WIN16's own blocks and module records moved to a store outside the map. A library DGROUP grows by moving. Six arenas sized in eighths. Discardable code also lives in the store. | 124.34.1, 124.34.4.11 |
| Libraries | `W16_NLIB` raised from 8 to 16. `GetModuleFileName` answers another task's file. | 124.34.1.3-4 |
| Missing imports | 15 GDI functions, the by-name `SELECTOBJECT`, and 17 USER, KEYBOARD, KERNEL and spooler functions. | 124.34.2-3 |
| Focus | A window another task shows takes the focus. Keys reach a modal box. | 124.34.5 |
| Walls 1-10 | The `#32768` popup window. OBM bitmaps. Class names over 16 characters. `SetHandleCount`. Hidden top-level windows get their os8088 window at first show. A `WH_MSGFILTER` chain per task. GDI tables of 52 objects and 42 bitmaps on kern_mega, with `W16_NMISS` 32 there (64 again since round 3). `LoadMenuIndirect` reads the program's selector. A 32 KB USER heap in the store. A `WM_MDISETMENU` handler that wrote into WIN16's own code. A menu item's 08h byte starts its shortcut column. | 124.34.4.1-10, 124.34.4.12 |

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
