; =============================================================================
; os8088 - files.inc
;
; The Disk window - a minimal file manager for the FAT data floppy
; (SPEC.md 22). FOUR of the user's windows may be open at once, each on its
; own drive and its own folder (KIND_FILES, cap VIEW_SLOTS + 1: the fifth pool
; block is the Standard File chooser's, SPEC.md 38.1). No boot-time window;
; app_launch creates one on demand (fm_kinit is the KD_INIT), and CMD_FILES
; dispatch / desk_click reach it through files_open / files_open_drive, which
; front an existing window on the target, or create one, or - at the cap -
; move the frontmost one there.
;
; THE RULE THE WHOLE MODULE RESTS ON (SPEC.md 22): paints read the window's
; own cache, and a listing mount writes straight into it. There is no global
; listing (SPEC.md 22.6.3): fmv_load aims dsk_dest_x at the window's FS_VSEG
; claim, mounts, and aims it back at nothing - and that claim is what
; W_PAINT, fm_layout and the hit-tester read, so a repaint, a drag, a raise
; or a wm_paint_all costs ZERO floppy I/O. Anything that acts calls fmv_sync
; first, which re-lists only when the acting window's (drive, cwd) is not the
; one currently mounted.
;
; Per-window state is an FS_SIZE-byte KD_POOL block (fm_pool, FM_NSLOT x
; FS_SIZE: the user's four and the chooser's) that app_launch allocates and
; hands to fm_kinit in DI. fm_vp_set
; publishes the acting window's block, cache segment and instance record
; into [fm_vp] / [fm_vseg] / [fm_vinst], and fm_layout mirrors the fields
; the 400-line painter reads on its hot path - it uses every register
; including BP and has none free to thread a pointer through.
;
; The window is RESIZABLE (KD_WFLAG = WF_SIZABLE, the one built-in that is)
; and the directory SCROLLS, in either of two views: a list (16px rows:
; icon + name + size) or an icon grid (78x40 cells). Nothing may bake in
; the template's 320x200: fm_layout derives every coordinate both the
; painter and the hit-tester use from the live window record, in one
; place, so they can never disagree (SPEC.md 22 "Live layout").
;
; Opening an entry - a double-click, Enter, or File > Open - goes through
; ONE routine, fm_open_sel, which branches on the SPEC.md 19 type word: a
; package posts index+1 to [ld_pending] AND its own state block to
; [ld_pwin] (ui.inc runs loader_run after the lock drops, and loader_run
; syncs to that window before resolving the index - the index means nothing
; anywhere else); a FOLDER re-lists this window and nothing else - listing,
; cache, title, selection, scroll.
;
; The window also owns the menu bar. fm_menus (below) is Locator's SECOND
; SPEC.md 12.2 menu set: same AM_NAME, so the bar still reads 'Locator',
; but a real AM_ONCMD - fm_oncmd - so File/Edit/Nav/Disk are this
; window's commands rather than the desktop's. fm_oncmd runs under the gfx
; lock exactly like W_ONCLICK, which is why three of its commands are
; POSTED (inst_launch_post / ui_post_cmd) instead of called: see the jump
; table's per-entry comments, and SPEC.md 22 for the binding list.
;
; A RIGHT-press in the content pops a context menu at the pointer instead
; (fm_rclick, SPEC.md 12.4). Three static descriptors - file row, folder
; row, empty space - feed the SAME FMC_* ids through the SAME fm_jmp table,
; so no command has a second implementation and none can drift into
; disagreeing with itself about which side of the lock it is on. That
; matters most where there is no bar at all: a WF_FULL window (SPEC.md
; 11.2) has no menu bar, and the popup plus the keyboard are all it has.
;
; The three commands that need an answer - New Folder..., Rename... and
; Delete - ask for it in the status line rather than in a dialog (there is
; no dialog kind and no focus concept): FS_EDIT turns W_ONKEY into an input
; line that SWALLOWS EVERY KEY - binding, because otherwise the first letter
; of "BAK" would switch to drive B: - and the two naming modes filter each
; character through diskw.inc's own dskw_char, so the line shows exactly the
; bytes that will be stored.
;
; Delete's line is a CONFIRMATION, not an editor, and it is the only thing
; standing between a menu click and a file that is gone: this system has no
; undo and no trash. So it names the file, and Enter is the only key that
; means yes - every other one, and every click, means no.
;
; The paint/onkey/onclick procs and fm_oncmd all run with the gfx lock
; already held by the caller (SPEC.md 11/12.2) and never lock, block or
; spawn; files_open / files_open_drive take the lock
; themselves.
;
; **This module is `.cold` (SPEC.md 2.6).** Its code has a CS of its own, so
; a routine the kernel reaches from outside is a six-byte resident thunk in
; kernel.asm under the PUBLIC name, and the body here carries an `_x` suffix;
; calls that leave the cold set go out through `KERNEL_SEG:cw_*`. Two things
; are on the author rather than the build: CS is NOT KERNEL_SEG here, so
; nothing may take a kernel segment from it, and DATA stays in `.text` - the
; section toggles below are that, and a `db`/`dw` added on the wrong side of
; one is read at the wrong segment with no diagnostic at all.
; =============================================================================

; --- layout constants (content-relative, SPEC.md 22) -------------------------
FM_ROW_H    equ 16              ; list row height, px
FM_ROW_Y0   equ 22              ; row area top (both views)
FM_DBLCLK   equ 9               ; double-click window, ticks
FM_SB_W     equ 14              ; scroll bar width
FM_PEN_X    equ 8               ; the left inset of every row icon and every
                                ; left-aligned run (fm_pen8): a multiple of 8,
                                ; and at least 7, the most fm_tiles' inward
                                ; rounding can cut (fm_scrollpaint, 22.11.1.1)

%ifdef OS88UI_SBDRAG
; THE DISK WINDOW'S THUMB-DRAG POLICY (SPEC.md 13.10.5.4), and both halves of
; it are the WINDOW's rather than the element's - which is 13.10.1's rule
; still holding.
;
; **THE 8086 RATE IS 0 AND THAT IS NOT A COP-OUT.** A scroll here is
; fm_scroll_by - a gfx_scroll blit plus a relettering of every newly exposed
; row - and PERFORMANCE.md prices one 78-cell row at ~71 ms on a 4.77 MHz
; 8088. A thumb dragged the length of a 200-file listing with the view
; following would be seconds of repaint behind a hand that had already
; stopped: PERFORMANCE.md Part 1's VISIBLE REDRAW, which is invisible in an
; emulator and is exactly why the rate is a number rather than a cadence.
;
; **A 286 IS A DIFFERENT MACHINE AND GETS A DIFFERENT NUMBER** (13.10.5.4.1).
; The drag's commit here is `fm_scroll_by` past its blit tier - the whole
; window - and it is the CHEAPEST of the bars measured for that section:
; **116.9 ms** on a 4.77 MHz 8088 with a CGA, against Note Pad's 383.8 and
; TeXPad's 417.3 (docs/reports/SBRATE-COMMIT-COST-2026-09-11.md). It takes
; the shared number anyway, because 2 has headroom for all three and the
; difference between 6 and 9 commits a second is not one anybody can see.
; os88ui_sbrate picks between the two on [cpu_tier] - a FACT, not a guess
; about speed (PERFORMANCE.md rule 7). `make SBRATE=n SBRATE286=n` sweeps it.
%ifndef FM_SBRATE
%define FM_SBRATE 1             ; ticks between commits; 0 = the release
%endif                          ; commits and nothing before it
%ifndef FM_SBRATE286
%define FM_SBRATE286 1          ; ...and what a 286 or better is given. EQUAL
%endif                          ; to the above because 1 is the FLOOR - the
                                ; rate is counted in ticks and there is nothing
                                ; faster to hand a 286 (13.10.5.4.1)
;
; ...AND THE PAUSE COMMIT (13.10.5.4.2), which is a different trigger and not
; another value of the one above: a one-shot timer re-armed on every W_ONDRAG
; fires only after this many ticks in which the thumb did not move. It takes NO
; tier pair, because it is how long a PERSON pauses when they mean "show me"
; and that is the same half second on every machine.
%ifndef FM_SBIDLE
%define FM_SBIDLE 9             ; ticks of stillness before the view arrives;
%endif                          ; 9 = 494 ms. 0 = no pause commit at all
%endif
; --- the band under the rows: the edge, then the status line (SPEC.md 22.20)
; The row area is UNCHANGED by all three of these - [fm_listb] is still
; ch-19, so fm_fit is what it always was and not one row of files was spent
; on the edge. What paid for it is the nine rows of dead white that sat
; BELOW the status text, which the text is now more nearly centred in.
FM_STAT_UP  equ 12              ; status text top, measured up from the
                                ; content's bottom. It was 17, which put the
                                ; text 2 rows under the row area and 9 above
                                ; the frame - top-heavy in its own band even
                                ; before there was an edge to clear
FM_EDGE_H   equ 7               ; ...and the edge band between the last row and
                                ; that text, which fm_more_mark owns
FM_EDGE_CHV equ 1               ; the chevrons' top row within it...
FM_EDGE_RUL equ 5               ; ...and the solid rule's, BELOW them: what
                                ; says "there is more" has to be on the
                                ; CONTENT's side of the boundary, or it reads
                                ; as trim under the line rather than as the
                                ; list carrying on past it
FM_STAT2_DY equ 15              ; a two-line prompt's FIRST line, measured up
                                ; from the status line (SPEC.md 22.3/22.12).
                                ; It was a literal 9 at three sites, which put
                                ; that line's last glyph row exactly ON the
                                ; rule - and fm_stat_line is an opaque run, so
                                ; it whited the edge out across the whole
                                ; window. Nothing would have put it back:
                                ; fm_status_only is what retires a prompt and
                                ; it draws the status line and nothing else.
                                ; FM_EDGE_H + 8 is the smallest value that
                                ; clears the band, and it lands the line
                                ; wholly inside the row area, which is where
                                ; that line has always deliberately been drawn
%if FM_STAT2_DY < FM_EDGE_H + 8
%error "files.inc: a two-line prompt's first line reaches into fm_more_mark's band - it is an OPAQUE run and would white the edge out (SPEC.md 22.20)"
%endif
%if FM_EDGE_RUL + 1 >= FM_EDGE_H || FM_EDGE_CHV + 3 > FM_EDGE_RUL
%error "files.inc: the edge band does not hold the chevrons, the rule and a clear row between them (SPEC.md 22.20)"
%endif

; --- THE SMALLEST THIS WINDOW IS STILL A DISK WINDOW (SPEC.md 11.100.2) -------
; Both numbers are read off fm_layout rather than chosen, which is what makes
; them survive a layout change: the name budget is (cw - 96)/8 characters, so
; 192 of content is exactly where a full 8.3 name fits BESIDE the size column
; and the scroll bar; and fit = (H - 60)/16 rows, so 92 is exactly two of them
; under the header and the buttons and above the status line. The chrome needs
; no floor of its own - fm_draw_core already drops the Refresh button below
; cw 76 and the view toggle below 142, so it degrades on its own and both
; survive at this width anyway.
FM_MIN_W    equ 194             ; = 192 of content + the 1px frame either side
FM_MIN_H    equ 92              ; = 2 file rows, header, buttons, status line

; --- the two header buttons (SPEC.md 22.18) ----------------------------------
; ONE description each, in fm_btab below: the painter and all three edges read
; it, so what is drawn and what is clickable cannot drift - which is exactly
; what they had done. The painter measured from [fm_rgt] (absolute) and the
; hit test from [fm_cw] (content-relative), two arithmetics for one rectangle,
; and the label pens were three hand-computed constants that had to agree with
; the strings by hand.
FM_BTN_W    equ 63              ; both are 63 x 14, at content y 2..15
FM_BTN_H    equ 14
FM_BREFRESH equ 1               ; ...and their ids, which are also [fm_dbtn]'s
FM_BVIEW    equ 2
FM_BGO      equ 3               ; ...and the CHOOSER's column (SPEC.md 38.3):
FM_BCANCEL  equ 4               ; Open|Save, Cancel, Drive. Only a chooser has
FM_BDRIVE   equ 5               ; them; fm_brect hands their rect to fdlg.inc
FM_MKEEP    equ 0FFFEh          ; FS_SEL while fmv_sync_x re-lists IN PLACE:
                                ; fmv_store keeps the multi-selection (22.27)
FM_BBAND    equ 0FFFFh          ; ...and the DRAG SELECT's arm (SPEC.md
                                ; 22.27): no button's id, so fm_onup's fire
                                ; spends it and matches nothing. ALL ONES, so
                                ; fm_onclick arms it with an `or`, a byte
                                ; shorter than the `mov`
%if FM_BBAND != 0FFFFh
  %error "fm_onclick_x arms FM_BBAND with `or word [os88ui_armw], -1`"
%endif
FM_CHCOLW   equ 72              ; ...whose column is this wide, taken off the
                                ; content width by fm_layout for that block
FM_ESAVE    equ 8               ; FS_EDIT: the Save chooser's name box (38.5)
FMI_CELL_W  equ 80              ; icon-view cell - 80 and not 78 so that every
                                ; column starts on a byte (SPEC.md 22.11.1.1):
                                ; the content origin is a multiple of 8
                                ; (11.94.1) and 80 keeps every cellx one, so
                                ; the ICON at cellx+32 is byte-aligned in all
                                ; of them. 78 gave 0, 78, 156 = 0, 6, 4 mod 8
FMI_CELL_H  equ 40

; Everything else - buttons, status line, rows that fit, columns - comes
; from fm_layout at run time (the window resizes).

; --- per-window state block (KD_POOL, 4 x 24 bytes; SPEC.md 22/29.3) --------
; One block per open window, allocated and cascaded by app_launch, handed to
; fm_kinit in DI, and reached everywhere else through [fm_vp]. FS_CLKT moves
; with FS_SEL or not at all: shared, a click on row 3 in one window followed
; within FM_DBLCLK ticks by a click on row 3 in ANOTHER would compose into a
; double-click and launch a package.
FS_SEL      equ 0               ; word: selected DIRECTORY index (not a row),
                                ; 0xFFFF = none
FS_SCRL     equ 2               ; word: first visible row
FS_CLKT     equ 4               ; word: birth tick of this window's last click
FS_N        equ 6               ; word: entries in this window's cache, 0..32
                                ; (0..1,023 under DSK_BIGDIR, SPEC.md 22.6.4)
FS_CWD      equ 8               ; word: the folder it shows (first cluster,
                                ; 0 = the root)
FS_DRV      equ 10              ; byte: the drive it shows
FS_MOK      equ 11              ; byte: 1 = that listing came from a good mount
FS_VIEW     equ 12              ; byte: 0 = list, 1 = icon grid
FS_EDIT     equ 13              ; byte: the status-line editor is armed here
                                ; +14 and +15 WERE FREE: FS_FERR and FS_LDST,
                                ; the FERR_* of the last file operation in
                                ; this window and the LD_* of the last load it
                                ; posted. Both were per window because a
                                ; status line is a report about what the user
                                ; did HERE, and [ld_status] is one global - so
                                ; a failed load put 'Bad package' on every
                                ; open Disk window at once, two of them each
                                ; claiming to have been asked. A verdict is a
                                ; TOAST now (SPEC.md 59.5) and belongs to no
                                ; window at all, which DISSOLVES that question
                                ; rather than answering it. The offsets were
                                ; left as a hole deliberately - every one below
                                ; is hand-written, so FS_SIZE never moved - and
                                ; both have since been spent, +14 on FS_2UP and
                                ; +15 on FS_IOFH. The hole is CLOSED: the next
                                ; per-window byte costs FM_MAXWIN of them.
FS_2UP      equ 14              ; byte: 1 = this window's LAST PAINT left a
                                ; two-line prompt's first line up in the row
                                ; area (SPEC.md 22.20.1). One of the two free
                                ; bytes above, and it has to be PER WINDOW:
                                ; the Disk window is multi-instance, so a
                                ; global was cleared by another window's paint
                                ; while a prompt was still on this one's glass
FS_IOFH     equ 15              ; byte: the HIGH byte of where the ICON slots
                                ; start inside this window's own cache, 0 = it
                                ; has none (SPEC.md 22.6.1). The low byte is
                                ; always zero and is asserted to be below, so
                                ; one byte carries the whole offset.
                                ;
                                ; A CACHE KEEPS THE SHAPE IT WAS FILLED WITH,
                                ; and [dsk_nmax] is the volume mounted LAST -
                                ; which after fmv_reload_all is whichever Disk
                                ; window the inst_tab walk ended on. Reading
                                ; the global here drew one window's icons out
                                ; of another window's arithmetic: measured, a
                                ; hard disk's window after a drop from a
                                ; floppy, every icon a block of stripes made
                                ; of its own directory entries. It cannot be
                                ; derived from FS_VKB either - fmv_fit only
                                ; ever GROWS the claim, so a window back from
                                ; a hard disk holds a 32-entry listing in a
                                ; 64-entry claim
FS_VSEG     equ 16              ; word: this window's listing-cache claim
                                ; (SPEC.md 50.2), 0 = none - fm_kinit claims
                                ; VIEW_KB and the instance's teardown frees
                                ; it, so nothing here has a close hook
FS_VKB      equ 18              ; byte: how many KB that claim actually is.
                                ; Under DSK_BIGDIR it GROWS with the folder
                                ; (1KB floor, re-claimed at a re-list,
                                ; SPEC.md 22.6.4). Without it, ONE SIZE -
                                ; every volume lists DSK_NENT entries, so
                                ; fm_kinit's VIEW_KB covers the machine and
                                ; no window is re-claimed (SPEC.md 22.6). It was two while a
                                ; driver-backed volume could list more. The
                                ; byte stays: a refusal clears FS_VSEG and
                                ; this says so, which is the documented
                                ; fallback rather than an error
FS_DIRTY    equ 19              ; byte: the refresh debt (SPEC.md 22.8), spent
                                ; by fm_focus when the window next comes to
                                ; the front. THREE VALUES, because a listing
                                ; has no shared home any more
                                ; (docs/plans/LISTING-HOME-PLAN.md 13):
                                ;   0  nothing owed
                                ;   1  CACHE AND PIXELS are both stale - a
                                ;      file operation changed this folder
                                ;      since the cache was built, so coming
                                ;      to the front costs a re-list
                                ;   2  the CACHE IS FRESH and only the pixels
                                ;      are old. fmv_bcast hands a sibling the
                                ;      new listing but does not redraw it, so
                                ;      what that window owes is a REPAINT and
                                ;      nothing more
                                ;
                                ; The split exists because the global snapshot
                                ; is gone: fm_focus used to spend a 1 by
                                ; copying that snapshot, which was free, and
                                ; the only thing left to copy it from now is
                                ; a MOUNT. Telling the two debts apart is what
                                ; keeps the sibling case cheaper than it was
                                ; rather than dearer - it pays nothing at all
                                ;   3  the CACHE'S ENTRIES ARE FRESH and its
                                ;      ICON REFERENCES are not - the shed took
                                ;      the machine-wide store (SPEC.md 25.9.5),
                                ;      so every reference names a row that no
                                ;      longer exists. It is its own value
                                ;      because the repair is neither of the
                                ;      other two: a re-list would re-scan, re-
                                ;      sort and re-harvest a listing that is
                                ;      perfectly good, and a repaint would draw
                                ;      the same dangling references again
FSD_CACHE   equ 1               ; ...the three values, named
FSD_PIXELS  equ 2
FSD_ICONS   equ 3
FS_FREE     equ 20              ; word: KB free on the volume this window is
                                ; showing, 0xFFFF = not known. Read ONCE per
                                ; mount, in fmv_load, because counting it
                                ; walks the whole FAT (SPEC.md 22.7)
FS_USED     equ 22              ; word: KB summed over this folder's listed
                                ; entries, 0xFFFF = not known. Derived from
                                ; the window's own cache, so it costs no I/O
                                ; and follows the cache the paint reads

; --- the remembered path (docs/plans/completed/TITLE-PLAN.md) - KERN_BIG ONLY --------------
; The folders this window was walked DOWN through, so that going back up can
; name what it arrives at. A folder's name is free on the way down (the row
; the user clicked) and the kernel used to throw it away, so on the way up it
; had nothing left to say and the caption read 'Folder'.
;
; It records the USER'S NAVIGATION and never the volume's identifiers, which
; is what makes it the same code on a FAT floppy and on a redirected volume
; (SPEC.md 62.9.1 - a handle is opaque to the kernel, so nothing keyed on one
; could work there). The alternatives all needed I/O to print a string: the
; name of a folder is only in its PARENT's listing, so deriving it costs a
; whole mount - ~12 sectors, seconds of motor on the target machine, under
; the gfx lock, to change a word in a title bar.
;
; kern_small keeps the caption it ships today. This is 33 bytes a window plus
; a helper, for a caption, on a build whose whole reason is a 128KB machine.
PTH_LOST    equ 0               ; byte: how many levels BELOW the deepest one
                                ; PTH_BUF records this window currently is.
                                ; It is what keeps the thing honest at depth:
                                ; a path too long for the buffer is COUNTED
                                ; rather than half-recorded, so the names come
                                ; back as it unwinds and no level can ever be
                                ; given its ancestor's name
PTH_BUF     equ 1               ; 'SYSTEM\DOS', NUL-terminated
PTH_MAX     equ 32              ; ...bytes of it, the NUL included: two 8.3
                                ; names with room, three ordinary ones
PTH_SIZE    equ PTH_BUF+PTH_MAX

%ifdef KERN_BIG
FS_PATH     equ 24              ; PTH_SIZE bytes, the block above
FS_FREEH    equ FS_PATH+PTH_SIZE    ; word: the HIGH halves of FS_FREE and
FS_USEDH    equ FS_FREEH+2      ; FS_USED, which on this build are BYTES in
                                ; a dword (SPEC.md 22.7.1): two decimals of
                                ; a K or an M need what a KB word threw away.
                                ; 0xFFFF here is the not-known sentinel - a
                                ; FAT volume never reaches 4GB
%ifdef OS88_FAT32
FS_CWDH     equ FS_USEDH+2      ; word: FS_CWD's HIGH word, a FAT32 folder
                                ; (SPEC.md 19.12.3) - kern_mega only, so
                                ; kern_big's block is the size it was
FS_SIZE     equ FS_CWDH+2
%else
FS_SIZE     equ FS_USEDH+2      ; = the Disk kind's KD_SSIZE. The MULTI-
                                ; SELECTION (SPEC.md 22.27) is not in it any
                                ; more: it was 8 bytes here, one bit per entry
                                ; of a 64-entry listing, and a listing runs to
                                ; DSK_NENT = 1,024 now (22.6.4) - so it is
                                ; FM_MSELB bytes at the head of the window's
                                ; own listing claim, which is heap and is
                                ; only there while the window is. The Shift
                                ; anchor is ONE word for every window,
                                ; fm_anch: only the front window takes a
                                ; gesture
%endif
%else
FS_SIZE     equ 24              ; = the Disk kind's KD_SSIZE
%endif

; --- THE SHAPE OF A WINDOW'S LISTING CLAIM (SPEC.md 22.6.4) -----------------
; [0, FV_DOFF)        the multi-selection bitmap, one bit per entry
; FV_DOFF ...         FS_N entries of DSK_DE_STRIDE
; FS_IOFH x 256 ...   FS_N icon-reference bytes, on the 256-byte boundary
;                     PAST the entries (dsk_ioffx)
; ...sized by fmv_load to the folder it holds, never under VIEW_KB, and cut
; back to fit after every store.
%ifdef DSK_BIGDIR
 %ifdef FM_MSEL
FM_MSELB    equ DSK_NENT/8      ; the bitmap: a bit for every entry the
FV_DOFF     equ 128             ; ceiling allows, 128 bytes at 1,024 - a
  %if FV_DOFF != FM_MSELB       ; LITERAL, because tools/os88geom.py mirrors
   %error "FV_DOFF is the bitmap's size, DSK_NENT/8"   ; it for the harness
  %endif
 %else
FV_DOFF     equ 0
 %endif
FV_FIX      equ FV_DOFF + 127   ; a claim's bytes beyond 25 an entry: the
                                ; bitmap and the most the boundary can pad
FV_IOSH     equ 7               ; FS_IOFH x 128 is the index's base: the
                                ; shift a HOST reader applies (os88geom)
%else
FV_DOFF     equ 0
FV_IOSH     equ 8               ; ...and x 256 on kern_small (22.6.1)
%endif

FM_MAXWIN   equ VIEW_SLOTS      ; the USER's Disk windows: fm_count's cap
FM_NSLOT    equ FM_MAXWIN + 1   ; ...and the pool's blocks = the kind's
                                ; KD_CAP: the fifth is the Standard File
                                ; chooser's whenever one is up, which fm_count
                                ; does not count - so a dialog is never refused
                                ; for want of a Disk window (SPEC.md 38.1)
FV_ICONS    equ DSK_NENT*DSK_DE_STRIDE  ; icon images start here inside a
                                ; FLOPPY-sized slot; a driver-backed volume's
                                ; is [dsk_ioff], and fmv_iofs answers both
FV_ICOIX    equ 0               ; SPEC.md 25.8.5's index, and it is the FIRST
                                ; thing in the icon REGION rather than the
                                ; last. It sat above the pool so that
                                ; fmv_iofs's answer stayed a multiple of 256 -
                                ; FS_IOFH holds that answer in ONE BYTE - and
                                ; the objection recorded there was to putting
                                ; it BETWEEN the entries and the region, which
                                ; would make the region base 800. Inside the
                                ; region at offset 0 the base is still 768,
                                ; and the BODY base below is computed rather
                                ; than stored, so it is free to be 832.
                                ;
                                ; WHY IT HAD TO MOVE: the pool's size was
                                ; per-volume - 16 on a floppy, DSK_VENT out of
                                ; a driver's own claim - so an index ABOVE the
                                ; pool sat at an offset that MOVED WITH THE
                                ; VOLUME KIND, and nothing recorded which kind
                                ; a slot was filled with. Below the pool it is
                                ; at a fixed offset, and no window gains a
                                ; byte of state. SPEC.md 25.9 then took the
                                ; bodies out entirely and 22.6 the donated
                                ; claim, so neither half of that can recur -
                                ; the reasoning is kept because the FIELD's
                                ; position is what it bought
FV_ICOBODY  equ DSK_ICOIX_N     ; ...so the bodies start after it
%ifdef DSK_BIGDIR
 %if (DSK_NENT*25 + FV_FIX + 1023) / 1024 > 255
  %error "FS_VKB is a byte: the ceiling's claim must be under 256KB"
 %endif
 %if (FV_DOFF + DSK_NENT*DSK_DE_STRIDE + 127) / 128 > 255
  %error "FS_IOFH carries the reference index's base in 128-byte units, in a byte"
 %endif
%elif DSK_NENT*DSK_DE_STRIDE + DSK_ICOIX_N > VIEW_KB*1024
  %error "the view cache no longer fits VIEW_KB: entries, then one REFERENCE byte per entry (DSK_ICOIX_N). fm_kinit claims VIEW_KB and fmv_store then writes this much into it, so the overflow lands on whatever the heap handed out next"
%endif
FM_HDRMAX   equ 48              ; fm_hdrbuf's size: the header and the status
                                ; line are both staged whole and truncated
                                ; afterwards, and the longest of them is the
                                ; delete confirmation (SPEC.md 22)

section .cold                   ; cold code (SPEC.md 2.6): resident, but in a
                                ; segment of its own, so it costs KERN_CODE_MAX
                                ; nothing. DS is still KERNEL_SEG, so every data
                                ; reference below is unchanged - but the DATA is
                                ; not, and stays in .text at every toggle here

; -----------------------------------------------------------------------------
; files_init - reset module state (no window is created at boot, SPEC.md 22)
; in:  nothing
; out: nothing
; clobbers: nothing (flags only)
; Every state variable is set here rather than assumed from .bss's zero.
; -----------------------------------------------------------------------------
section .ovl                   ; BOTH kernels (SPEC.md 2.5.3.3): it was the
                                ; blob on kern_small, and kmain_o needed that
                                ; room - its one call is before the mount
                                ; (docs/plans/LAST-DROP-BYTES.md row 6). kmain runs
                                ; this once and no window exists yet to want
                                ; it again. Zero outbound calls
files_init_x:
    push ax
    push cx
    push di
    push es
    push ds
    pop es
    xor ax, ax                  ; every block reads as a window that never
    mov di, fm_pool             ; existed until fm_kinit fills one.
    mov cx, FM_NSLOT * FS_SIZE  ; **AX AND NOT AL**, which is the same two
    cld                         ; bytes: `stosb` does not touch the
    rep stosb                   ; accumulator, so it arrives at the eleven
                                ; stores below still zero and they are 37
                                ; bytes rather than 61 - `mov word [m], imm`
                                ; being six bytes and 20 clocks where
                                ; `mov [m], ax` is three and 14. They are
                                ; ordered by what AX has to hold and each
                                ; keeps the comment that says why it is set
    mov [fm_elen], ax           ; nothing is being typed anywhere (fm_ebuf[0]
                                ; too), nothing is awaiting a confirmation,
                                ; and no window has
    mov [fm_onam], al           ; asked how much room is left
    mov [fm_odir], al
    mov [fm_tdirty], ax
    mov [fm_vseg], ax           ; no acting window yet: two of the three
    mov [fm_vinst], ax          ; published words are 0 - the global snapshot
    mov [fm_seed_cwd], ax       ; rather than a cache - and the third is slot
%ifdef OS88_FAT32
    mov [fm_seed_cwh], ax
%endif
    mov [fm_seed_nam], ax       ; 0, below
    inc ax
    mov [fm_seed_drv], al       ; the seed the first launch would consume
    mov ax, fm_pool
    mov [fm_vp], ax             ; ...and the acting window is slot 0
    pop es
    pop di
    pop cx
    pop ax
    retf

; -----------------------------------------------------------------------------
; fm_kinit - KD_INIT for the Disk kind (SPEC.md 29.3): a whole new window
; in:  BX = window ptr, DI = state ptr, SI = instance record
; out: nothing (all registers preserved)
;
; The title is aimed at the INSTANCE RECORD's I_NAME rather than at the
; template's literal, which is what makes the window's caption, its dock
; tile (SPEC.md 30) and its Task Manager row (SPEC.md 28) all follow the
; folder from one 16-byte write. app_launch has already copied KD_NAME
; ('Disk') in there, so the caption is never blank even if the mount fails.
;
; This is also where the new window's listing comes from: app_launch has no
; argument channel, so the caller parked the target in fm_seed_* (the
; [cp_sel]-before-KIND_CTRL precedent, SPEC.md 31) and fmv_load pulls it in
; here. KD_INIT runs on the UI task with NO lock held - except the Standard
; File chooser's, which fdlg_open launches under its requester's held gfx lock
; ([inst_lkhd], SPEC.md 38.6). A mount is legal either way, as it is in any
; window callback.
; -----------------------------------------------------------------------------
section .cold                   ; ...and back: fm_kinit_x is a KIND's, run
                                ; whenever a Disk window opens
%if FS_SEL != 0 || FS_SCRL != 2 || FS_CLKT != 4 || FS_N != 6 || FS_VIEW != 12 || FS_EDIT != 13 || FS_2UP != 14 || FS_IOFH != 15 || FS_VSEG != 16 || FS_VKB != 18 || FS_DIRTY != 19
  %error "fm_kinit_x STOSWs FS_SEL, FS_SCRL, FS_CLKT, FS_N, steps over FS_CWD/FS_DRV/FS_MOK, then FS_VIEW..FS_DIRTY as four words"
%endif
fm_kinit_x:
    call kentc_di               ; AX..DI banked; it leaves through kretfc_di

%ifdef KERN_SMALL
    push bx                     ; THE PREVIOUS TENANT OF THIS KD_POOL BLOCK
    mov dx, [di+FS_VSEG]        ; (22.6.1) IS FREED HERE, and on this kernel
                                ; that is not tidiness: the cache is purgeable
                                ; and so owned by MEM_P_VIEW + this slot
    call fmv_owner              ; (50.6), which mem_free_rec's owner walk
    call mem_free_x             ; cannot reap - a tag is nobody's instance. A
                                ; 0 (no tenant) is mem_find_own's refusal, on
                                ; a window's open (pass 21, -4). A
                                ; window that closed left its claim standing,
    pop bx                      ; and the block it names is about to be a
                                ; DIFFERENT window's. Shedding it then would
                                ; zero the new tenant's FS_VSEG. (DX is not
                                ; banked: the ladder has it for the caller,
                                ; and nothing reads it before wm_minsize's
                                ; `mov dx, FM_MIN_H` - kernel size pass 21)
%endif                          ; (kern_big's wheel is fm_cls's, 13.18.3)
    xor ax, ax                  ; EVERY field a fresh window starts from,
    push di                     ; as words off one zero, by STOSW (kernel size
    dec ax                      ; pass 17, -10: ES = DS, app_launch - KD_INIT's
    stosw                       ; one caller - having set it for wm_create's
    inc ax                      ; template copy) and BEFORE the claim, which
    stosw                       ; only ever writes FS_VSEG/FS_VKB on success:
    stosw                       ; no selection (FS_SEL), scrolled to the top,
    stosw                       ; no click, nothing listed - then past FS_CWD,
    scasw                       ; FS_DRV and FS_MOK (the scasw pair only reads
    scasw                       ; and writes flags) - list view, no half-typed
    stosw                       ; name, no prompt, no icon slots, no claim and
    stosw                       ; no debt: FS_VIEW..FS_DIRTY as four words
    stosw                       ; (the %if above pins the layout) - a reopened
    stosw                       ; window
    pop di                      ; never resumes one. FS_2UP: no prompt of the
                                ; LAST tenant's left up in the row area.
                                ; FS_DIRTY: a KD_POOL block is REUSED (SPEC.md
                                ; 29.3), and a window closed while it still
                                ; owed a refresh must not hand that debt to
                                ; the next window in its slot. FS_IOFH: the
                                ; cache has NOTHING in it yet, whatever the
                                ; last tenant left (22.6.1). And the listing
                                ; cache itself: VIEW_KB of the heap,
                                ; owned by THIS instance so its teardown
                                ; frees it (SPEC.md 50.2/50.4). ONE SIZE
                                ; covers every volume, so this is the only
                                ; claim a window's cache ever needs (22.6)
    call fm_vp_set              ; BX = the window: make it the acting one -
    call fmv_fit                ; FIRST, so that fmv_fit's claim is owned by
                                ; and declared for THIS record. fmv_owner
                                ; reads [fm_vinst] on kern_big, which this
                                ; publishes, and fm_settitle below finds the
                                ; record the same way. No room: the window
                                ; still works, it just re-reads the global
                                ; snapshot to paint. On kern_big the claim is
                                ; MOVABLE (SPEC.md 66.5.6), the owner off the
                                ; record just published - which is 66.5.6.2's
                                ; whole fix: the fence in mem_movable (`yours,
                                ; or not at all') once compared the claim's
                                ; owner against the PREVIOUS acting window's
                                ; slot and refused. On kern_small it is
                                ; PURGEABLE instead, so it is never moved and
                                ; never declared: mem_can_move refuses a cache
                                ; outright, and the shed gives it back

    lea ax, [si+I_NAME]         ; the record's 16-byte name field, which
    mov [bx + W_TITLE], ax      ; inst_set_name zero-filled and NUL-capped
%ifndef REDRAWFULL              ; the reference build (SPEC.md 22.14) leaves
                                ; the Disk window off the raise cache, which
                                ; is where it was before
    or word [bx + W_FLAGS], WF_SAVEU
%endif
                                ; ...and it PROMISES its content stands still
                                ; while it is not drawing (SPEC.md 11.96.1),
                                ; so a window dragged over it and away again
                                ; puts its pixels back with one blit instead
                                ; of the most expensive W_PAINT in the system.
                                ; 11.96.1 named this window as the one that
                                ; could NOT make that promise, because 22.8
                                ; re-lists a dirtied folder on the way to the
                                ; front; the answer is that fmv_store is the
                                ; one place a re-list lands and it drops the
                                ; cache there, so the promise is kept by
                                ; construction rather than by an app's word
                                ; (SPEC.md 22.14). It has no worker, so the
                                ; other disqualifier cannot arise
    mov cx, FM_MIN_W            ; **THE FLOOR NOTHING MAY CUT THROUGH**
    cmp word [fdlg_win], 0xFFFF ; THE STANDARD FILE CHOOSER (SPEC.md 38.1):
    jne .notch                  ; fdlg_open marks the launch, and this is the
    mov [fdlg_win], bx          ; one place that sees the window AND the block
    mov [fdlg_blk], di          ; before app_launch's wm_show paints them
    mov ax, [fdlg_ttl]          ; ...and its caption is the QUESTION, 'Open'
    mov [bx + W_TITLE], ax      ; or 'Save As', where a Disk window's is its
                                ; folder (which the dock still shows)
    add cx, FM_CHCOLW           ; ...and its floor has the button column on
.notch:
    mov dx, FM_MIN_H            ; (SPEC.md 11.100.2). This window is the one
    KDOOR wm_minsize              ; the field found it on: dropped low on a
                                ; 200-row CGA it was clamped until it showed
                                ; the header, the two buttons and the status
                                ; line with NOT ONE FILE ROW between them -
                                ; a window that is technically a Disk window
                                ; and cannot be used as one
%ifdef KERN_BIG
    mov byte [fm_dbtn], 0       ; (the release, the pause timer and the drag
%endif                          ; are fm_cls's slots, SPEC.md 11.104.) A
                                ; KD_POOL block is REUSED, so a window closed
                                ; mid-gesture must not hand a pressed button
                                ; to the next one in its slot
    mov word [bx + W_MENUS], fm_menus
                                ; the Disk browser IS Locator's window
                                ; (SPEC.md 12.3): fronting it keeps Locator
                                ; in the bar rather than swapping it for an
                                ; app named 'Disk' - it just swaps Locator's
                                ; desktop menus for its file-manager ones

%ifdef OS88_FAT32
    mov ax, [fm_seed_cwh]       ; DX:[dsk_ch] (SPEC.md 19.12.3)
    mov [dsk_ch], ax
%endif
    mov al, [fm_seed_drv]
    mov dx, [fm_seed_cwd]
    call fmv_load               ; DI = block: mount, then fill its own cache
    mov si, [fm_seed_nam]       ; the folder's name when the caller knew it
%ifdef KERN_BIG
    call fm_pthseed             ; a KD_POOL block is REUSED, so the path is
%endif                          ; cleared rather than assumed empty (a reused
                                ; block keeps its last owner's bytes)
    call fm_settitle
    and word [fm_tdirty], 0     ; app_launch's wm_show draws this window whole
                                ; a moment from now, caption included - do not
                                ; leave the first self-repaint owing a strip
                                ; that is already correct (`and`: app_launch
                                ; reads no flag after KD_INIT - kernel size
                                ; pass 18, -1)
    jmp kretfc_di

; =============================================================================
; The view cache (SPEC.md 2.3/22.1)
;
; Each window owns one listing claim (FS_VSEG: VIEW_KB, grown per folder on
; DSK_BIGDIR, SPEC.md 22.6.4) that a loud mount writes straight into (SPEC.md
; 22.6.3): the multi-selection bitmap, the entries at FV_DOFF and their
; reference index. The claim is not addressable through DS, which is why
; reads and the fmv_take copy go through disk.inc's dsk_copy_out /
; dsk_copy_seg rather than a plain rep movsw.
; =============================================================================

; -----------------------------------------------------------------------------
; fm_click_in - a press's opening, left or right (fm_onclick, fm_rclick)
; in:  SI = the window
; out: fm_vp_set's (BX = SI, DI = its block); [fm_wased] and AL = the FS_EDIT
;      it had, and any editor ended. The two callbacks spelled it out twice
; -----------------------------------------------------------------------------
fm_click_in:
    call fm_svp_set
    mov al, [di+FS_EDIT]
    mov [fm_wased], al
    jmp fm_edit_end

; -----------------------------------------------------------------------------
; fm_vp_set - publish the acting window's view
; in:  BX = window ptr
; out: DI = [fm_vp] = its state block (every other register preserved),
;      [fm_vseg] = its cache segment, [fm_vinst] = its instance record (0 if
;      the window is unowned). DI IS AN OUTPUT since size pass 8: six of its
;      ten callers loaded it straight back, and the other four never read the
;      DI they had
;
; Everything in this module that reads per-window state reads it through
; [fm_vp], and every listing read goes through [fm_vseg]. Both are published
; HERE and nowhere else - the same "computed in one place so they can never
; disagree" rule fm_layout already lives by. A painter or hit-tester that
; skips this reads the PREVIOUS window's directory: wrong names, wrong icons,
; and a double-click that opens the wrong file.
; -----------------------------------------------------------------------------
fm_svp_set:                     ; ...with the window in SI (BX comes back
    mov bx, si                  ; holding it, as the callers had it)
fm_vp_set:
    push bx
    KDOOR inst_win_owner              ; DI = record, or 0; BX preserved
    mov [fm_vinst], di
    or di, di
    jz .none
    mov di, [di+I_SPTR]         ; the kind's KD_POOL block...
    cmp di, fm_pool             ; ...which for a file-manager window is one
    jb .none                    ; of ours. Bounded rather than trusted: every
    cmp di, fm_pool + FM_NSLOT*FS_SIZE     ; write below goes through it.
    jb .have
.none:
    mov di, fm_pool             ; cannot happen - app_launch binds the window
                                ; before it runs KD_INIT - but slot 0 keeps
                                ; every access below inside the pool if it does
.have:
    mov [fm_vp], di
    mov bx, [di+FS_VSEG]        ; 0 = this window has no cache; every reader
    mov [fm_vseg], bx           ; below falls back to the global snapshot
    pop bx
    ret

; -----------------------------------------------------------------------------
; fmv_copy_in - CX bytes from the acting window's cache into kernel scratch
; in:  SI = slot offset, DI = kernel offset, CX = byte count (even)
; out: nothing (all registers preserved)
; -----------------------------------------------------------------------------
fmv_copy_in:
    push ax                     ; NOT kentc_di: two of these a row, on the
    push bx                     ; scroll-paint path, and the shared prologue
    push dx                     ; costs ~160 clocks a call over four pushes
    push si                     ; (kernel size pass 9 measured it)
    mov dx, [fm_vseg]
    or dx, dx
    jnz .have

    ; --- NO STORE, AND NO FLOOR TO FALL BACK TO (13.1) ---------------------
    ; This read the GLOBAL snapshot at the matching offset, and there is no
    ; global snapshot: a window with no claim was given a QUIET mount, so it
    ; has FS_N = 0 and its painter asks for no rows at all. The zero below is
    ; belt and braces rather than a path - and it is worth the six bytes,
    ; because the value [dsk_dseg] holds when there is no destination is 0,
    ; and a copy from segment 0 reads the INTERRUPT VECTOR TABLE and draws it
    ; as file names.
    push es
    push ds                     ; (AX is zeroed below: kernel size pass 16)
    pop es
    push di
    shr cx, 1
    xor ax, ax
    cld
    rep stosw                   ; an all-zero entry: no name, type 0
    pop di
    pop es
    jmp short .out
.have:
    mov ax, ds                  ; the kernel segment, out of DS: this module
                                ; is .cold, so CS is COLD_SEG (SPEC.md 2.6)
    call dsk_copy_seg_x
.out:
    pop si
    pop dx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; fmv_iofs - where the icon images start inside a cache slot
; in:  nothing
; out: BX = the slot-relative offset
; clobbers: BX (the output), flags
;
; A slot MIRRORS the listing it was filled from, so its shape follows
; [dsk_nmax]: 768 bytes of entries then 2KB of icons on a floppy, 1,536 then
; 4KB on a driver-backed volume (SPEC.md 22.6) - DSK_DE_STRIDE apiece, which
; is the listing's width and not DSK_DE_SIZE's.
; -----------------------------------------------------------------------------
%ifdef DSK_BIGDIR
; ...and ON THIS BUILD it is the shape of DI's OWN listing (SPEC.md 22.6.4):
; the 128-byte boundary at or past its FS_N entries, which is what dsk_ioffx puts
; the index at when a mount fills the claim. In: DI = the state block
fmv_iofs:
    push ax
    push dx
    mov ax, DSK_DE_STRIDE       ; (the stride as the immediate and FS_N as
    mul word [di+FS_N]          ; the operand: -2 against a DX load)
    add ax, FV_DOFF + 127       ; past the bitmap and on to dsk_ioffx's
    and al, 80h                 ; boundary, the same arithmetic, one `add`
    xchg ax, bx
    pop dx
    pop ax
    ret
%else
fmv_iofs:
    push ax
    push dx
    mov ax, [dsk_nmax]
    mov dx, DSK_DE_STRIDE       ; the LISTING's stride, which a cache mirrors
    mul dx
    mov bx, ax
    pop dx
    pop ax
    ret
%endif

; -----------------------------------------------------------------------------
; fmv_viofs - where they start inside the ACTING WINDOW'S OWN CACHE (22.6.1):
; BX = the slot-relative offset, off [fm_vp]. Written in fmv_get_dir, its one
; caller, since kernel size pass 14 - the reasoning stays here, with the
; assertion it explains
;
; fmv_iofs above answers for the GLOBAL snapshot, whose shape IS [dsk_nmax] -
; and that is the volume mounted LAST, which is not this window's after
; fmv_reload_all has walked every one of them. The shape a slot was FILLED
; with is recorded in FS_IOFH when it is filled, and this is the only reader.
;
; FS_IOFH = 0 is "no cache of its own", where fmv_copy_in falls back to the
; global snapshot - so this defers to fmv_iofs there, or the offset this hands
; out and the base fmv_copy_in subtracts from it would be two different
; volumes' arithmetic.
; -----------------------------------------------------------------------------
%if ((DSK_NENT * DSK_DE_STRIDE) & 0xFF)
%error "FS_IOFH holds an icon base in ONE byte: DSK_NENT*DSK_DE_STRIDE must be a multiple of 256. It is 1,536 at a stride of 24 and was 2,048 at 32 - a stride that is not a multiple of 8 breaks it"
%endif

; -----------------------------------------------------------------------------
; fmv_get_dir - stage one entry out of THIS window's cache
; in:  AX = entry index (0..31; callers bound it by FS_N)
; out: SI -> dsk_ent, holding that entry's DSK_DE_STRIDE meaningful bytes
; clobbers: SI (the output), flags
;
; Deliberately lands in disk.inc's OWN dsk_ent rather than a second buffer:
; every consumer in this module keeps the plain "SI ->" pointer it had back
; when the listing was a single global.
; -----------------------------------------------------------------------------
fmv_gdtype:                     ; ...and compare its TYPE word with 2, the
    call fmv_get_dir            ; folder test four callers made: CF = 1 a
    cmp word [si+16], 2         ; file, ZF = 1 a folder, neither '..' (19.5)
    ret

fmv_get_dir:
    push ax
    push cx
    push di
    push dx                     ; index * DSK_DE_STRIDE. A MULTIPLY, because
    mov cx, DSK_DE_STRIDE       ; the stride is no longer a power of two;
    mul cx                      ; index <= DSK_NENT so DX is 0, and it is
    pop dx                      ; banked because this routine's contract is
%if FV_DOFF                     ; (past the multi-selection's bitmap, SPEC.md
    add ax, FV_DOFF             ; 22.6.4)
%endif
    xchg ax, si                 ; "clobbers SI" (AX is popped below)
    mov di, dsk_ent             ; CX is still DSK_DE_STRIDE: `mul` writes DX:AX
    call fmv_copy_in            ; ...and keeps DI, so SI -> dsk_ent is DI's
    mov si, di                  ; (kernel size pass 18: -1 each, the `xchg`
    pop di                      ; and the register move under `mov si, imm`)
    pop cx
    pop ax
    ret

; -----------------------------------------------------------------------------
; fmv_ld_ent - stage the entry at AX out of A NAMED window's own cache
; in:  AX = entry index, DI = that window's state block. Its FS_VSEG must not
;      be 0 - the caller has looked, because with no cache fmv_copy_in falls
;      back to the GLOBAL snapshot and the whole point of this entry is that
;      the global is not this window's directory
; out: CF=0 with SI -> dsk_ent, holding DSK_DE_STRIDE meaningful bytes;
;      CF=1 = AX is past FS_N and nothing is staged
; clobbers: SI (the output), CF
;
; fmv_get_dir reads the ACTING view, which [fm_vp]/[fm_vseg] name and which
; fm_vp_set is the only writer of. The loader is not a painter and has no
; acting window: what it has is [ld_pwin], the state block of whoever POSTED
; the index, and SPEC.md 22.1 is explicit that this "may not be the one
; currently mounted". So this banks the acting view, borrows it and puts it
; back - two words rather than a second writer of a pair whose whole rule is
; that they have exactly one (SPEC.md 22.6.1). [fm_vinst] is untouched
; because nothing on the loader's path reads it.
;
; docs/plans/LISTING-HOME-PLAN.md wave 1 is what this is for: the launch path
; was the last consumer that needed the GLOBAL snapshot to BE a particular
; window's directory, and making it so is a loud mount - the scan, the sort
; and one int 13h per type-1 file - on every double-click.
; -----------------------------------------------------------------------------
fmv_ld_ent:
    cmp ax, [di+FS_N]           ; the window's OWN count, which fmv_load and
    jb fmv_dient                ; fmv_take both write whether or not the
    stc                         ; claim stood (SPEC.md 22.6.1)
    ret

; -----------------------------------------------------------------------------
; fmv_dient - stage entry AX out of the view A STATE BLOCK names
; in:  AX = entry index, DI = the state block
; out: SI -> dsk_ent; CF = 0 always
; clobbers: SI (the output), CF
;
; The borrow, without the bound - `fmv_ld_ent` above is this with `FS_N` in
; front of it, and `fm_measure` is the other caller, walking its own `FS_N`
; for a window that need not be the acting one (`fmv_reload_all` calls
; `fmv_load` for every window there is).
;
; It defers to `fmv_get_dir`, so a state block whose `FS_VSEG` is 0 reads the
; FLOOR listing exactly as that routine does - which is right for as long as
; there is one, because `fmv_load` retires the destination only for a window
; that HAD a claim (docs/plans/LISTING-HOME-PLAN.md 13.5 commit 1).
; -----------------------------------------------------------------------------
fmv_dient:
    push word [fm_vp]           ; the acting view, banked...
    push word [fm_vseg]
    push bx
    mov [fm_vp], di             ; ...borrowed...
    mov bx, [di+FS_VSEG]
    mov [fm_vseg], bx
    call fmv_get_dir            ; SI -> dsk_ent
    pop bx                      ; ...and put back. A pop does not touch CF,
    pop word [fm_vseg]          ; so the clc below is the only thing that
    pop word [fm_vp]            ; writes it
    clc
    ret

; -----------------------------------------------------------------------------
; fmv_get_icon - stage one icon slot out of THIS window's cache
; in:  AX = entry index (0..31)
; out: SI -> dsk_ico, holding 64 bytes (all-zero = no icon)
; clobbers: SI (the output), flags
; -----------------------------------------------------------------------------
fmv_get_icon:
    cmp word [fm_vseg], 0       ; SPEC.md 25.9: with no cache of its own the
    je dsk_get_icon_x           ; painter reads the GLOBAL reference bytes,
                                ; and dsk_get_icon_x is that indirection,
                                ; landing in the same dsk_ico with the same
                                ; "all-zero = none"
    push ax
    push bx
    push cx                     ; (no SI: it is the output. No DX: nothing
    push di                     ; below writes it - fmv_iofs, fmv_copy_in and
                                ; dsk_ico_stage all keep it; kernel size pass
                                ; 18, -2)
    ; fmv_viofs, written at its one call (kernel size pass 14 - SI is this
    ; routine's output, so it needs no bank here)
    mov si, [fm_vp]
    mov bh, [si+FS_IOFH]
    xor bl, bl
%ifdef DSK_BIGDIR
    shr bx, 1                   ; 128-byte units (SPEC.md 22.6.4); ZF = none
%else
    or bh, bh
%endif
    jnz .viofs
    call fmv_iofs               ; no cache: the global's, for the reason above
.viofs:
    add ax, bx                  ; THIS WINDOW'S index, not the global's - the
                                ; one place the two can differ (22.6.1), and
%if FV_ICOIX                    ; the whole of its icon region now
    add ax, FV_ICOIX
%endif
    xchg ax, si                 ; (AX: reloaded below, popped at the end)
    mov di, dsk_ico             ; TWO bytes, because fmv_copy_in moves words.
    mov cx, 2                   ; The second is the next entry's reference, or
    call fmv_copy_in            ; the first byte past the array and still
                                ; inside the claim; it is overwritten below
    mov al, [dsk_ico]
    call dsk_ico_stage          ; ...and THE BODY COMES OUT OF THE ONE STORE
                                ; (SPEC.md 25.9). The window used to carry its
                                ; own copy of every body - 64 bytes an entry -
                                ; which is what a volume-independent key makes
                                ; unnecessary: the reference resolves whatever
                                ; is mounted now. Staging it - the resolve,
                                ; the 64-byte copy and the all-zero fallback -
                                ; is disk.inc's routine and was written out a
                                ; second time here. It answers SI -> dsk_ico
                                ; itself, on every exit (dsk_get_icon_x leans
                                ; on that too): no `mov si` here (pass 18, -3)
    pop di
    pop cx
    pop bx
    pop ax
    ret
; -----------------------------------------------------------------------------
; fmv_winof - which window owns the state block in DI? (the inst_tab walk)
; in:  DI = state block
; out: BX = its window ptr and CF = 0, or CF = 1 = no live record owns it
; clobbers: nothing else (flags)
;
; It walks inst_tab and so finds a HIDDEN window too, because a minimized Disk
; window still owns a raise cache somebody has to drop. There used to be a
; second walk of this shape - fm_win_of, over wm_zord, answering only about a
; VISIBLE window - and it went with files_poster, its only caller (SPEC.md
; 22.17), so there is one answer to "which window owns this block" again.
; -----------------------------------------------------------------------------
; fmv_ifirst / fmv_inext - walk the LIVE Disk-window instance records
; in:  ifirst nothing; inext SI = the record it last answered
; out: CF=0 and SI -> the next record whose I_STATE is 1 and whose I_KIND is
;      KIND_FILES; CF=1 = there is no such record left. SI and the flags are
;      the only things touched - CX is NOT the counter any more
;
; Seven routines in this file carried this eight-instruction scaffold. It is
; NOT fm_count's: that one asks I_STATE != 0, live OR dying, which is a
; different question about a different set.
;
; IT IS instance.inc's inst_next (SPEC.md 29.1.1) WITH TWO FILTERS FOLDED IN,
; and the two were written independently to the same design - same
; `inst_tab - I_RECSZ` start, same pointer bound, same CF contract. They stay
; separate because THIS one is `.cold` and that one is `.text`, which are
; different address spaces (SPEC.md 2.6): a near call between them is a jump
; into the wrong segment and a thunk costs more than either body. fm_reloc,
; the one routine here in `.text`, walks neither: it finds its blocks by
; value (kernel size pass 21).
; -----------------------------------------------------------------------------
fmv_ifirst:
    mov si, inst_tab-I_RECSZ
fmv_inext:
    add si, I_RECSZ
    cmp si, inst_tab+INST_MAX*I_RECSZ
    jae .eot
    cmp byte [si+I_STATE], 1
    jne fmv_inext
    cmp byte [si+I_KIND], KIND_FILES
    jne fmv_inext
    ret                         ; CF = 0: the `cmp` was EQUAL
.eot:
    stc
    ret

; -----------------------------------------------------------------------------
; fmv_here - WHERE THIS WINDOW STANDS, in fmv_load's own convention
; in:  DI = a window's state block
; out: AL = the drive, DX = the directory's first cluster
; clobbers: AL and DX (the outputs) - the flags are NOT touched, a `mov` of
;           memory into a register setting none and a `call` preserving them
;
; Six bytes that were written out eight times in this file and `assoc.inc`,
; always as this exact pair and always straight into `fmv_load`, `fm_repath`
; or `dsk_chdir`. It is a routine because those are the two halves of ONE
; fact - a folder is a volume AND a cluster, and SPEC.md 19.2's root is
; cluster 0 on whichever drive - so a site that reads one without the other
; is a bug, and a shared reader is where that gets noticed.
; -----------------------------------------------------------------------------
fmv_here:
    mov al, [di+FS_DRV]
    FS_CWD_LD dx, di            ; DX:[dsk_ch] on kern_mega (SPEC.md 19.12.3)
    ret

; -----------------------------------------------------------------------------
; fmv_ishere - does the state block in DI show the folder the globals hold?
; in:  DI = state block
; out: ZF = 1 yes - its drive is [disk_drive] AND its folder is [dsk_cwd],
;      and then DL = the drive and AX = the folder: dsk_chdir_q_x's own
;      arguments, which fmv_sync_x hands straight on
; clobbers: AX, DL, flags
;
; The question fmv_sync_x, fmv_mark and fmv_bcast each asked in eighteen
; bytes of their own (kernel size pass 9).
; -----------------------------------------------------------------------------
fmv_ishere:
    mov dl, [di+FS_DRV]         ; DL and not AL, at the same size: all three
    cmp dl, [disk_drive]        ; callers bank DX in their KENT frame
    jne .r
%ifdef OS88_FAT32
    mov ax, [di+FS_CWDH]        ; the high word in [dsk_ch], where every
    mov [dsk_ch], ax            ; caller's next dsk_chdir* wants it, and AX
    cmp ax, [dsk_cwd+2]         ; left the LOW word: AX holding the high one
    jne .r                      ; sent New Folder into cluster 10001h
%endif
    mov ax, [di+FS_CWD]
    cmp ax, [dsk_cwd]
.r:
    ret

; -----------------------------------------------------------------------------
; fm_owed - THE FRONT WINDOW IS OWED A LOOK, and say so once (SPEC.md 22.8)
; out: nothing (every register and the flags preserved)
;
; The other half of a debt. Marking `FS_DIRTY` says WHAT a window owes; these
; two bytes are how it gets PAID without waiting for a click that never comes
; - the window just marked may be the one under the pointer, so `[fm_fchk]`
; puts the check on the UI task's next pass and `[ui_post]` is SPEC.md 13.13's
; once-only wake.
;
; Four sites wrote the pair out longhand - `fmv_mark`, `fmv_icostale`,
; `fm_fmt_home` and, on kern_small, `fmv_demote`. They are ONE fact and
; splitting them is the bug: a mark with no wake is a stale window that heals
; only on the next click, which is the failure 22.8 exists about.
;
; `menu_activate` is deliberately NOT converted: it is `.text`, and a near
; call from there into `.cold` is a jump into the wrong segment (SPEC.md 2.6)
; that assembles perfectly and runs somewhere else.
; -----------------------------------------------------------------------------
fm_owed:
    mov byte [fm_fchk], 1
    inc byte [ui_post]          ; nonzero is all it means, and a wrap after 256
    ret                         ; posts costs one tick (the sweep, SPEC.md 13.12)

; -----------------------------------------------------------------------------
; fmv_winof_vp: the same, with the `mov di, [fm_vp]` its callers
; spelt at the call (kernel size pass 14: it falls into the body)
fmv_winof_vp:
    mov di, [fm_vp]
fmv_winof:
    push si
    call fmv_ifirst
    jc .none
.scan:
    cmp di, [si+I_SPTR]
    je .found
    call fmv_inext
    jnc .scan
.none:
    pop si
    stc
    ret
.found:                         ; (CF = 0: the `cmp` was EQUAL, and mov
    mov bx, [si+I_WIN]          ; and pop keep it)
    pop si
    ret

; -----------------------------------------------------------------------------
; fmv_store - copy the global mount snapshot into one window's slot
; in:  DI = state block
; out: nothing (all registers preserved); FS_SEL = none and FS_SCRL = 0,
;      because every index into the old listing is meaningless now - both
;      callers reset the pair right before calling, so it moved in here
;      (kernel size pass 9)
;
; THE ONE PLACE A WINDOW'S LISTING IS REPLACED, which is what makes it the one
; place the RAISE CACHE (SPEC.md 11.96) has to be dropped: that cache is a
; picture of this window drawn from the listing it is about to stop having, so
; putting it back would be docs/FIELD-NOTES.md 4's bug with the stale half on
; the glass. Every route in goes through here - fm_focus's re-list, a paste's
; fmv_reload_all, a sibling adopting the snapshot in fmv_bcast, and every
; navigation - so no new one can forget (SPEC.md 22.14).
; -----------------------------------------------------------------------------
fmv_store:
    call kentc_di               ; KENT: push ax..di
%ifdef FM_MSEL
    cmp word [di+FS_SEL], FM_MKEEP
    je .mkeep                   ; ...and the multi-selection: every index in
    call fm_mzero               ; it is as meaningless as FS_SEL (22.27) -
.mkeep:                         ; unless fmv_sync_x is re-listing in place
%endif
    or word [di+FS_SEL], -1     ; `or`/`and` for the two `mov`s: fmv_winof
    and word [di+FS_SCRL], 0    ; writes the flags first (kernel size pass 17)





    call fmv_winof              ; BEFORE the .none early-out: a window with no
    jc .nowin                   ; view claim paints from the global snapshot,
    call KERNEL_SEG:wm_su_stale  ; which is changing under it too - and it is
                                ; STALE rather than merely uncached (SPEC.md
                                ; 11.96.16.1): this window's pixels are the
                                ; folder as it was, and fmv_bcast leaves a
                                ; SIBLING in exactly that state on purpose,
                                ; so nothing may bank them until it is redrawn
.nowin:
    call fmv_fit                ; a window whose fm_kinit claim was refused
                                ; gets another chance before anything is copied
    xor bx, bx                  ; BH = FS_IOFH's 0 for .none below: ONE store
    mov ax, [di+FS_VSEG]        ; of the byte on both arms, where there was a
                                ; zero first and the shape after it (kernel
                                ; size pass 18, -2; nothing between reads it)
    or ax, ax
    jz .none                    ; no cache: nothing to write it into, and
                                ; nothing but the GLOBAL shape to read it
                                ; back with (SPEC.md 22.6.1)
%ifdef DSK_BIGDIR
    mov dx, [di+FS_N]           ; the index bytes to carry (DX is free here:
%endif                          ; fmv_copy_out banks it, kretc_di restores it)
    push di
    call fmv_iofs               ; BX = where the icons start in a slot

    ; **THE COPY IS SKIPPED WHEN THE MOUNT ALREADY WROTE HERE**
    ; (docs/plans/LISTING-HOME-PLAN.md 13). fmv_load hands this window's own
    ; claim to dsk_dest_x, so the entries and the reference index below were
    ; written straight into it and the two block copies would be 1,600 bytes
    ; of a block onto itself.
    ;
    ; IT IS A TEST AND NOT A SECOND ENTRY POINT, because fmv_store has the
    ; other caller too: fmv_take, which fm_focus and fmv_bcast reach with the
    ; FLOOR listing live and a different window's claim to fill. One routine,
    ; and the condition is the thing that is actually true.
    cmp ax, [dsk_dseg]
    je .shape
    mov si, [dsk_doff]
%if FV_DOFF
    mov di, FV_DOFF             ; entries after the bitmap, and the bitmap is
    lea cx, [bx-FV_DOFF]        ; NOT copied: it is the destination's own
                                ; selection, which this routine has just
                                ; emptied (one `lea`: the flags die at the
                                ; copy - kernel size pass 18)
%else                           ; (SPEC.md 22.6.4)
    xor di, di
    mov cx, bx
%endif
    call fmv_copy_out
    ; SPEC.md 25.8.5: the cache MIRRORS the listing - one index byte per entry
    ; - so both halves are block copies and the window holds what the listing
    ; holds instead of expanding it back to one body per entry. The first
    ; version of this DID expand, to keep fmv_get_icon's contract; carrying
    ; the pool through instead deletes that loop AND a whole KB of every
    ; window's claim.
    mov si, [dsk_ioff]          ; ...AND THE INDEX, WHICH IS ALL THERE IS NOW
    mov di, bx                  ; (SPEC.md 25.9). The bodies used to follow it
%if FV_ICOIX                    ; and are in the machine-wide store instead, so
    add di, FV_ICOIX
%endif
%ifdef DSK_BIGDIR
    mov cx, dx                  ; FS_N of them, rounded up to the word
    inc cx                      ; fmv_copy_out moves (SPEC.md 22.6.4)
%else
    mov cx, DSK_ICOIX_N         ; a window carries one byte an entry rather
%endif
    call fmv_copy_out           ; than 64. IT IS fmv_copy_out NOW and not a
.shape:                         ; hand-rolled LOW_SEG copy: the index follows
    pop di                      ; the entries into whatever store the mount
%ifdef DSK_BIGDIR
    shl bx, 1                   ; (in 128-byte units on this build, 22.6.4)
%endif
.none:
    mov [di+FS_IOFH], bh        ; was given, so the two halves can no longer
                                ; name different segments
                                ; ...AND THE SHAPE IT WAS FILLED WITH, which
                                ; is this mount's and not whichever one paints
                                ; it next (SPEC.md 22.6.1). BL is 0 by the
                                ; assertion at fmv_viofs
    jmp short fmv_fit.kret      ; a neighbour's kretc_di (size pass 21)

; -----------------------------------------------------------------------------
; fmv_copy_out - CX bytes from the live listing into this window's slot
; in:  SI = source offset in [dsk_dseg], DI = slot offset, AX = the slot's
;      segment, CX = bytes (even)
; out: nothing (all registers preserved)
; -----------------------------------------------------------------------------
fmv_copy_out:
    push dx
    mov dx, [dsk_dseg]
    call dsk_copy_seg_x
    pop dx
    ret

; -----------------------------------------------------------------------------
; fmv_fit - make sure this window HAS a cache before the listing is copied
; in:  DI = state block
; out: nothing (all registers preserved)
;
; **IT WAS A RE-SIZE AND IT IS A RETRY** (SPEC.md 22.6). There were two listing
; sizes - a floppy's and the bigger one a driver-backed volume listed out of
; its driver's donated claim - so a window that clicked from one desktop icon
; to the other had to give its claim back and take a larger one. The donation
; is retired and there is one size, so the only thing left to decide is
; whether this window has a cache at all: fm_kinit claims one, and a window
; whose claim was REFUSED there gets another chance here rather than painting
; from the global snapshot for the rest of its life.
;
; A refused claim leaves FS_VSEG 0, which is the documented fallback and not an
; error: the window then paints from the global snapshot (SPEC.md 22.1) and
; costs floppy I/O it would otherwise have avoided.
;
; FS_VKB and FS_VSEG are set and cleared TOGETHER - here and at fm_kinit, the
; only two places either moves - so the one test covers both and there is no
; old block to give back first.
; -----------------------------------------------------------------------------
fmv_fit:
    call kentc_di
    cmp byte [di+FS_VKB], VIEW_KB
    jae .out                    ; we already hold one, and there is only one
                                ; size it could be
    call fmv_owner              ; BX = the owning instance slot
    mov ax, VIEW_KB
    call mem_claim_x
    jc .out                     ; refused: no cache, and that is a normal
    mov [di+FS_VSEG], dx        ; path (SPEC.md 50.3)
    mov [di+FS_VKB], al         ; VIEW_KB: mem_claim_x keeps AX (and BX)
%ifndef KERN_SMALL
    ; ...and DECLARED RELOCATABLE (SPEC.md 66.5.6) - purgeable on kern_small,
    ; so never movable there. It was fmv_movable, which banked AX, BX and the
    ; flags for this one caller; AX is kretc_di's to restore, .out rewrites
    ; BX, and nothing that calls fmv_fit reads a flag (kernel size pass 14).
    ; BX is STILL the owning instance slot the claim was made under: the
    ; claim keeps every register but DX, and a compaction inside it moves
    ; no instance record - so the second `call fmv_owner` that stood here is
    ; gone, with the immediate store above (kernel size pass 18, -4)
    mov ax, fm_reloc            ; (DX = the claim)
    call mem_movable_x
%endif
.out:
    mov bx, [di+FS_VSEG]        ; fm_vseg is what every reader looks at, and
    mov [fm_vseg], bx           ; this may just have changed it
.kret:                          ; (fmv_store's exit too)
    jmp kretc_di

%ifdef DSK_BIGDIR
; -----------------------------------------------------------------------------
; THE LISTING CLAIM'S ARITHMETIC (SPEC.md 22.6.4) - all of it in fmv_load,
; its one user (fmv_cap, fmv_need and fmv_rsz were routines of their own
; until kernel size pass 18 wrote each at its one call):
;   capacity  AX = FS_VKB x 32 entries (0 with no claim), the aim's AX
;   need      AL = the KB that holds AX entries: ceil(n / 32), never under
;             VIEW_KB and never past DSK_NENT's 32
;   resize    mem_regrow to AL KB, FS_VKB and FS_VSEG rewritten on success
; THIRTY-TWO AN KB, because it is a shift both ways and it is safe: an entry
; is 25 bytes - DSK_DE_STRIDE and its reference byte - so 32 of them are 800
; and the 224 left over is FV_FIX's bitmap and boundary pad from 2KB up; at
; VIEW_KB's 1KB the 32 fit exactly (the guard below). 1KB for every folder of
; 32 or fewer - every one the shipped disks have - and the ceiling's 1,024 is
; 32KB.
; ...and 1KB, the floor, holds its 32 EXACTLY rather than by that margin: the
; bitmap and 32 entries end on a 128-byte boundary (128 + 768 = 896), so the
; index starts there and the whole is 928 bytes
; -----------------------------------------------------------------------------
%if (DSK_NENT + 31) / 32 > 255 || 25*64 + FV_FIX > 2048 || VIEW_KB != 1
  %error "the listing claim's 32 an KB holds from 2KB up by the margin, FS_VKB is a byte, and fmv_load's floor is an `adc` that knows VIEW_KB is 1"
%endif
%if (DSK_NENT + 31) / 32 >= 0x40
  %error "fmv_load banks a grow's KB as the 'navigated' flags word: bit 6 (ZF) must be clear in every KB it can hold"
%endif
%if ((FV_DOFF + 32*DSK_DE_STRIDE + 127) & ~127) + 32 > 1024
  %error "a 1KB claim no longer holds the 32 entries its capacity says it does"
%endif
%endif

; -----------------------------------------------------------------------------
; fmv_owner - who owns this window's listing cache (internal)
; in:  DI = state block
; out: BX = the owner word mem_claim/mem_free want
; clobbers: BX (the output), flags
; -----------------------------------------------------------------------------
fmv_owner:
%ifdef KERN_SMALL
    push ax                     ; THE TAG, AND OFF THE BLOCK IN DI (SPEC.md
    mov ax, di                  ; 50.6): a purgeable claim's owner IS its
    sub ax, fm_pool             ; request, so this cache is MEM_P_VIEW plus its
    mov bl, FS_SIZE             ; fm_pool slot and not an instance at all -
    div bl                      ; which also makes the answer independent of
    cbw                         ; [fm_vinst], the ACTING window, so a shed can
    add ax, MEM_P_VIEW          ; ask about a window that is not the one in
    xchg ax, bx                 ; front. AL = the slot and AH the remainder;
    pop ax                      ; FS_SIZE is not a power of two, so it is a
    ret                         ; divide - and `div r/m8` takes its dividend
                                ; from AX alone, so DX is not in this at all.
                                ; The divisor is BL, the output's own byte,
                                ; and the slot (< FM_NSLOT) widens by `cbw`
                                ; (kernel size pass 21, -4)
%if FM_NSLOT > 127
  %error "fmv_owner widens the slot with cbw"
%endif
%else
    push di                     ; the instance in DI, where ld_slot reads it:
    mov bx, MEM_P_MSAVE         ; no AX to bank, and one way out (kernel size
    mov di, [fm_vinst]          ; pass 23, -5)
    or di, di
    jz .out                     ; cannot happen: fm_vp_set fills fm_vinst
                                ; before anything reaches here
    call ld_slot                ; ...and the same arithmetic, said in the same
.out:                           ; one place (ld_slot, `.cold` like this and
    pop di                      ; banking CX itself)
    ret
%endif

%ifdef KERN_SMALL
; -----------------------------------------------------------------------------
; fmv_demote - the shed took a Disk window's listing cache (SPEC.md 50.6)
; in:  BX = the MEM_P_VIEW owner whose block is going
; out: nothing (all registers and the flags preserved)
;
; mem_pg_forget's `.view` arm, dsk_fatw_demote's twin: this claim has TWO
; naming words and the protocol carries one. FS_VSEG in the window's own
; KD_POOL block is the fact, and [fm_vseg] is the mirror every reader looks at
; - republished by fm_vp_set on the next acting window, but a paint can come
; first, so it is cleared here when it named this block.
;
; Zeroing them IS the notice, which is the whole of the purgeable contract:
; files.inc's `.nocache` path is what a 0 there already means, and it is the
; documented fallback rather than an error.
; -----------------------------------------------------------------------------
fmv_demote:
    pushf
    push ax
    push dx
    push si
    lea ax, [bx-MEM_P_VIEW]     ; AX = the fm_pool slot
    mov dl, FS_SIZE
    mul dl
    add ax, fm_pool
    mov si, ax
    mov dx, [si+FS_VSEG]
    and word [si+FS_VSEG], 0    ; (flags dead: fm_owed, then a cmp)
    mov byte [si+FS_VKB], 0

    ; **AND THE WINDOW IS OWED A RE-LIST** (13.1). Shedding this used to cost
    ; the window its fast path and nothing else: it fell back to the GLOBAL
    ; snapshot and kept drawing. There is no global snapshot, so a shed
    ; window has no listing at all - and would simply go blank, silently,
    ; under memory pressure, which is the one condition nobody is watching.
    ;
    ; The debt is what heals it: fmv_fit re-claims at the next store, and
    ; fm_focus spends an FSD_CACHE by re-listing. [fm_fchk] is why it does
    ; not wait for a click - the shed window may be the FRONT one, where a
    ; focus change is a click that never comes (SPEC.md 22.8).
    mov byte [si+FS_DIRTY], FSD_CACHE
    call fm_owed

    cmp [fm_vseg], dx
    jne .out
    and word [fm_vseg], 0       ; (the popf below: no flag survives)
.out:
    pop si
    pop dx
    pop ax
    popf
    ret
%endif

; -----------------------------------------------------------------------------
; fmv_icostale - the shed took the icon STORE, so every reference dangles
; out: nothing; AX, CX, SI and the flags are spent (`ico_demote`'s header has
;      why: `mem_pg_forget` has already banked exactly those). DI, which it
;      has not, is banked here
;
; SPEC.md 25.9.5, and `fmv_demote` above is its shape. The difference is WHOSE
; claim went: that one is a single window's listing and this is the ONE store
; every window's reference bytes resolve against, so there is no owner to
; decode - the debt is every Disk window's at once.
;
; **IT IS FSD_ICONS AND NOT FSD_CACHE, WHICH IS THE WHOLE POINT.** The entries
; are untouched; it is the row numbers beside them that stopped meaning
; anything. A re-list would re-scan the directory, re-sort it and re-harvest
; it to rebuild a listing that never went stale - on the target machine that
; is the root directory's sectors plus an `int 13h` per package, where the
; repair is one `ASSOC.DAT` read and two walks of memory we already hold.
;
; A window that already owes the STRONGER debt keeps it: FSD_CACHE re-lists,
; and a re-list settles the references on its way past.
;
; `fmv_icostale_but` is the same walk with ONE window left out: the one whose
; listing is AX (`FS_VSEG`). `assoc_point` passes `[dsk_dseg]`, because a new
; association is learned INSIDE a mount's harvest, and the window that mount
; is filling has its document icons decided by pass 4b AFTER it - so marking
; it charged a window that was already right a repair and a second, identical
; paint straight after its first (SPEC.md 54.3.3). The shed passes nothing:
; its references can dangle in any window, the one being filled included.
; -----------------------------------------------------------------------------
fmv_icostale:
%ifdef OS88_ASSOC               ; assoc_point is the only one to leave a
                                ; window out, so kern_small walks them all
    mov ax, 0xFFFF              ; no window's listing lives at FFFF: skip none
fmv_icostale_but:
%endif
    push di                     ; **DI ALONE.** The contract above is the one
                                ; `mem_pg_forget` needs and it already holds:
                                ; the purge protocol brackets every demoter
                                ; arm with its own `pushf` and `push ax / bx /
                                ; cx / si`, so re-banking the flags, CX or SI
                                ; here would restore values its `.out` is
                                ; about to restore again. DI is the one this
                                ; walk spends that the caller did not bank
    call fmv_ifirst             ; **THE INSTANCE WALK AND NOT A `fm_pool`
    jc .done                    ; STRIDE**, which is `fmv_mark`'s manner four
.scan:                          ; routines up and is both smaller and truer:
    mov di, [si+I_SPTR]         ; the pool is FM_MAXWIN blocks whether or not
                                ; a window is standing on one, so a stride
                                ; walk has to ask `FS_VSEG != 0` to tell a
                                ; live slot from a free one - and that answer
                                ; is not the question, because a live window
                                ; whose claim was refused reads 0 there too.
                                ; fmv_ifirst/fmv_inext answer the question
                                ; itself: a LIVE instance of KIND_FILES
%ifdef OS88_ASSOC
    cmp [di+FS_VSEG], ax
    je .next                    ; the window being filled (see the header)
%endif
    cmp byte [di+FS_DIRTY], 0
    jne .next                   ; already owed something at least as strong
    mov byte [di+FS_DIRTY], FSD_ICONS
.next:
    call fmv_inext
    jnc .scan
.done:
    call fm_owed                ; ...and the front window is where a focus
                                ; change is a click that never comes (22.8)
    pop di
    ret

; -----------------------------------------------------------------------------
; fmv_icorefs - re-resolve THIS window's icon references (SPEC.md 25.9.5)
; in:  DI = the acting window's state block
; out: CF = 0 = done; CF = 1 = could not, and the caller must re-list instead
; clobbers: AX, CX, DX, SI and the flags - `fm_focus_x` banks all five at its
;           head and re-reads the drive and the cluster off the window record
;           on the `.relist` path a refusal here falls into, so restoring them
;           would be bytes spent on values nothing reads. BX and BP are banked:
;           BX is the window handle `.drawn` repaints through and BP belongs to
;           whoever far-called `fm_focus_x`
;
; THE REPAIR AFTER A SHED, and what it is NOT is the point: the window's
; entries never went stale, only the row numbers beside them, so this re-scans
; nothing, re-sorts nothing and reads no package's first sector. It stands on
; the folder quietly, absorbs the volume's `ASSOC.DAT` once, and walks the
; two passes a mount runs with no I/O in them at all. On the target machine
; that is ONE three-sector read against a re-list's root directory plus an
; `int 13h` per package.
;
; **THE ORDER IS THE WHOLE OF THE CARE HERE.** `[dsk_dseg]` may not be live
; across anything that can claim, because a claim compacts on its refusal
; path and this window's listing block MOVES (SPEC.md 66.5.10.2) - so the
; quiet chdir and `asc_use_x`, which both reach `mem_claim_x`, happen BEFORE
; the destination is aimed, and `FS_VSEG` is re-read afterwards rather than
; banked across them. `tools/dsegaudit.py` is what says so rather than this
; comment.
; -----------------------------------------------------------------------------
fmv_icorefs:
    push bx                     ; **ONLY BX AND BP**, because the one caller
    push bp                     ; banks the rest: `fm_focus_x` pushes AX, CX,
                                ; DX, SI and DI at its head and re-reads the
                                ; drive and the cluster out of the window
                                ; record on the `.relist` path a refusal here
                                ; falls into - so preserving AX, DX and SI
                                ; again would be four bytes to restore values
                                ; nothing reads. BX is the window handle
                                ; `.drawn` repaints through and is an ARGUMENT
                                ; rather than a local, and BP is the entry
                                ; count the two passes take; neither is the
                                ; caller's to have saved
    cmp word [di+FS_VSEG], 0
    je .no                      ; no cache of its own: it holds no reference
    call fmv_iofs               ; ...AND IT WAS FILLED AT TODAY'S SHAPE
%ifdef DSK_BIGDIR
    shl bx, 1                   ; (FS_IOFH counts 128-byte units: 22.6.4)
%endif
    cmp bh, [di+FS_IOFH]        ; (SPEC.md 22.6.1). A slot filled at another
    jne .no                     ; one puts its reference bytes somewhere this
                                ; walk would not write them, and the two
                                ; halves would be two volumes' arithmetic -
                                ; so hand it back and let a re-list settle it

    mov dl, [di+FS_DRV]         ; stand where the window stands, QUIETLY: no
    FS_CWD_LD ax, di            ; scan, no sort, no harvest - and free when we
    call dsk_chdir_q_x          ; are already there (SPEC.md 18.9.1)
    jc .no
%ifdef OS88_ASSOC
    call asc_use_x              ; THE ONE READ, and it is the whole repair's
                                ; cost: the bodies come back into the store
                                ; from this volume's own ASSOC.DAT, so the
                                ; walk below finds them without a sector
                                ; apiece. It re-reads rather than skipping,
                                ; because ico_demote cleared [ico_n] and
                                ; SPEC.md 54.7.4's guard is a compare on it
%endif
%ifndef DSK_BIGDIR
    xor bx, bx                  ; (dsk_dest_x's offset below, and the zero the
%endif                          ; store takes: kernel size pass 14, -1. On
                                ; DSK_BIGDIR the offset is FV_DOFF and the
                                ; zero an immediate: pass 18, -1)
%ifdef OS88_ASSOC
    cmp byte [di+FS_DIRTY], FSD_ICONS   ; ...AND THE READ MAY HAVE SHED THE
    jne .owes                   ; STORE ITSELF (SPEC.md 25.9.5.2): asc_use's
%ifdef DSK_BIGDIR               ; 5KB claim compacts, the compactor dissolves
    mov byte [di+FS_DIRTY], 0   ; the TRIV icon store, and ico_demote marks
%else
    mov [di+FS_DIRTY], bl
%endif
.owes:
                                ; every Disk window FSD_ICONS - THIS one too.
                                ; The two passes below resolve against the
                                ; store as it now stands, so this window's
                                ; mark is the debt they are about to pay.
                                ; Left standing, the next pass repaired it
                                ; again, the claim shed the store the paint
                                ; had re-made, and the UI task never went
                                ; idle with 5-10KB free (tests/regwork.py).
                                ; FSD_CACHE is stronger and is left alone
%endif
    mov dx, [di+FS_VSEG]        ; ...and ONLY NOW, re-read (see the header)
%ifdef DSK_BIGDIR
    mov bx, FV_DOFF             ; ...at the shape it was filled with: entries
    mov ax, [di+FS_N]           ; past the bitmap, the index past FS_N of them
    call dsk_dest_x             ; (SPEC.md 22.6.4)
    mov bp, ax                  ; (dsk_dest_x keeps AX: FS_N, read once)
%else
    call dsk_dest_x             ; (BX is 0 already, from above)
    mov bp, [di+FS_N]
%endif
    call dsk_icopass
%ifdef OS88_ASSOC
    call dsk_docpass
%endif
                                ; ...and retire it with the walk, which is
    call dsk_dest_0             ; fmv_load's own manner (NOWHERE is the
                                ; default): the destination is an argument and
                                ; belongs to one caller at a time
    CLC_OR_STC .no              ; (kernel size pass 15: the one caller's `jc`)
.out:
    pop bp
    pop bx
    ret

; -----------------------------------------------------------------------------
; fmv_load - mount a directory and fill ONE window's cache (SPEC.md 22.1)
; in:  AL = drive, DX = the directory's first cluster (0 = root),
;      DI = state block. Real floppy I/O; UI task only.
; out: nothing (all registers preserved)
;
; The global snapshot is rebuilt by the one validated pipeline (dsk_chdir ->
; disk_mount) and then copied into the window's slot. What lands in the block
; afterwards is what the mount ACTUALLY produced, not what was asked for: a
; failed mount leaves the volume at the root with the write gate shut
; (SPEC.md 19.2), and a window claiming to be inside a folder it never
; entered is a lie the user could act on.
; -----------------------------------------------------------------------------
; fmv_hload_vp: the same, with the `mov di, [fm_vp]` its callers
; spelt at the call (kernel size pass 14: it falls into the body)
fmv_hload_vp:
    mov di, [fm_vp]
fmv_hload:                      ; ...re-listing the folder DI already shows:
    call fmv_here               ; AL/DX off its own block, then fall in
fmv_load:
    call kentc_di               ; KENT: push ax..di






    xchg ax, dx                 ; dsk_chdir wants the drive in DL and the
                                ; cluster in AX. DH is the caller's AH now,
                                ; and nothing reads it: disk_mount_x takes
                                ; DL, and the grow's re-list below always
                                ; came round with DH = FS_VSEG's high byte.
                                ; BL, the copy this went through, was read
                                ; by nobody (kernel size pass 18, -5)

    ; --- WHERE THE LISTING GOES (docs/plans/LISTING-HOME-PLAN.md 13) --------
    ; This window's own claim, which it has held since fm_kinit. The mount
    ; writes the entries and their reference index straight into it, so what
    ; used to follow - two block copies out of a `.lowbss` buffer, 1,600
    ; bytes a navigation - is not a faster copy, it is no copy.
    ;
    ; A window whose claim was refused passes the floor listing instead and
    ; is exactly as it was. That arm is what 13.5's third commit removes,
    ; along with the floor.
    ;
    ; **THE STORE IS RE-CLAIMED BEFORE IT IS NAMED.** fmv_store's fmv_fit is
    ; the retry for a window with no claim - but it runs AFTER the mount, and
    ; the destination is read here, BEFORE it. On kern_small a shed takes the
    ; claim (fmv_demote) and owes a re-list, so the re-list named a 0 store,
    ; the mount went quiet, and fmv_store then re-claimed an EMPTY cache: the
    ; window read "0 files" until Refresh, measured on the 128KB machine by
    ; launching Gorillas over a GAMES window. Retried here, the listing lands.
%ifdef DSK_BIGDIR
    cmp dl, [di+FS_DRV]         ; THE FOLDER IT ALREADY SHOWS? A delete, a
    jne .nav                    ; paste, a Refresh or a sync re-lists in
    cmp ax, [di+FS_CWD]         ; place, and the claim it has is the size
%ifdef OS88_FAT32
    jne .nav                    ; (FS_CWD_CMPH through BX, which is the KENT
    mov bx, [dsk_ch]            ; frame's and free until FV_DOFF: -1)
    cmp bx, [di+FS_CWDH]
%endif
.nav:                           ; that folder needed a moment ago - so only
    pushf                       ; NAVIGATION cuts it back (ZF = 1: in place)
    mov word [dsk_hbud], DSK_HARV_MAX   ; the icon peeks THIS LISTING may
.again:                         ; spend, once and not per mount (22.6.4)
%endif
    call fmv_fit
    push dx                     ; (AX: dsk_dest_x keeps it - kernel size
                                ; pass 17)
    mov dx, [di+FS_VSEG]        ; 0 = this window has NO store, and there is
%ifdef DSK_BIGDIR               ; no floor to fall back to any more: the
    push ax                     ; mount goes quiet and the window paints
    mov al, [di+FS_VKB]         ; SPEC.md 22's refusal in its row area
    cbw                         ; instead of a listing (13.5 commit 3). AX =
    mov cl, 5                   ; as many entries as the claim holds - FS_VKB
    shl ax, cl                  ; x 32, 0 with no claim (FS_VKB <= 32, so the
    mov bx, FV_DOFF             ; `cbw` is exact; CX is nobody's until the
    call dsk_dest_x             ; [dsk_nover] read below) - past its bitmap
    pop ax                      ; (SPEC.md 22.6.4). It was fmv_cap, this its
                                ; one caller (kernel size pass 18)
%else
    call dsk_dest_b0
%endif
    pop dx                      ; (and NO BX banked round the aim:
                                ; dsk_chdir_x reads AX and DL alone, and the
                                ; next reads of BX are the `lea` below and the
                                ; retire's offset - [dsk_doff] with no
                                ; segment, which held the caller's BX before
                                ; and is read by nothing until the next aim.
                                ; Kernel size pass 18, -2)

    call dsk_chdir_x              ; a remount with [dsk_keepcwd] raised

    mov al, [disk_drive]        ; ...and now record what really happened
    mov [di+FS_DRV], al
%ifdef OS88_FAT32
    mov ax, [dsk_cwd+2]         ; CLU_LD dsk_cwd and FS_CWD_ST through AX,
    mov [dsk_ch], ax            ; the high word first (kern_mega size pass
    mov [di+FS_CWDH], ax        ; 3, -6)
%endif
    mov ax, [dsk_cwd]
    mov [di+FS_CWD], ax
%ifdef KERN_BIG
    CLU_TAXC or                 ; AT A ROOT - asked for, or fallen back to by
    jnz .haspath                ; a failed mount (SPEC.md 19.2) - so whatever
    lea bx, [di+FS_PATH]        ; this window remembers walking down through,
                                ; it is not in it. THE ONLY CLEAR SITE: every
    call pth_clear              ; way of ending at a root comes through here,
.haspath:                       ; so a new one cannot forget to (TITLE-PLAN 4)
%endif
    mov al, [dsk_mntok]         ; the write gate IS the mount's verdict, and
    mov [di+FS_MOK], al         ; unlike CF it survives the stores above. It
                                ; is 0 or 1 and nothing else (disk.inc's four
                                ; writers), which is FS_MOK's own encoding
    mov ax, [disk_nfiles]       ; the count FIRST: the destination is retired
    mov [di+FS_N], ax           ; two lines down and takes it with it

    ; --- AND THE DESTINATION IS RETIRED WITH THE MOUNT (13.1) --------------
    ; The listing is this window's now, read through [fm_vseg], and the
    ; floor buffer holds whichever folder was listed there LAST. So the
    ; global is left saying what it honestly holds - nothing - which is the
    ; state a quiet mount already leaves and which every consumer in the
    ; kernel is already gated on (`disk_nfiles != 0`, disk.inc).
    ;
    ; **[dsk_lstale] IS NOT RAISED.** The debt means somebody is OWED a
    ; listing, and after this nobody is: the window that wanted one has it.
    ; Raising it would put dsk_relist's loud remount in front of the next
    ; file operation, for a buffer with no reader.
    cmp word [di+FS_VSEG], 0    ; ...and ONLY for a window that had one: with
    je .kept                    ; no claim the listing IS the floor buffer and
    and word [disk_nfiles], 0   ; the global honestly describes it, which is
    mov byte [dsk_lstale], 0    ; what commit 3 removes along with the floor
.kept:

    call fmv_store              ; (which resets FS_SEL/FS_SCRL: every index
                                ; into the old listing is meaningless now)
    call fm_measure             ; the free/size line is about the listing we
                                ; just took, so it is read here and nowhere
                                ; else (SPEC.md 22.7)

    ; --- AND THE DESTINATION GOES BACK TO THE FLOOR ------------------------
    ; A `.bss` word may not name a heap claim across arbitrary time: this one
    ; is MOVABLE on kern_big and PURGEABLE on kern_small, and nothing would
    ; fix it. It names a claim for exactly the length of this routine, which
    ; is one mount plus two memory passes, and tools/dsegaudit.py is the
    ; standing proof that nothing in that span can reach a claim - fmv_fit
    ; above being the one exception, and it claims only for a window that had
    ; none, where this word is naming the floor.
%ifdef DSK_BIGDIR
    mov cx, [dsk_nover]         ; (read before the aim below zeroes it)
%endif
                                ; NOWHERE, which is now the default: the
    call dsk_dest_0             ; floor listing is gone and a mount with no
                                ; store is quiet (13.1); BX/DX come back
%ifdef DSK_BIGDIR               ; off the ladder
    ; --- THE CLAIM FOLLOWS THE FOLDER (SPEC.md 22.6.4) ---------------------
    ; AFTER the destination is retired, because a grow is a claim and a
    ; claim may compact (66.5.10.2; tools/dsegaudit.py). Entries that did
    ; not fit were COUNTED: grow to hold twice what fit plus those - exact on
    ; a FAT volume, whose scan counts every one, and a doubling on a
    ; redirected one, whose driver stops at its first refusal - and list
    ; again. Nothing that fit: cut the claim back to this folder's size -
    ; on NAVIGATION only, a re-list in place keeping what it has - never
    ; under VIEW_KB, which is what lets a folder of 32 or fewer come
    ; and go with no grow and no second mount at all. A grow refused keeps
    ; the listing that fit, which is the refusal SPEC.md 50.3 asks for
    mov ax, [di+FS_N]
    pop bx                      ; the flags banked at the top (BX is
    jcxz .size                  ; kretc_di's to restore)
    add ax, ax
    add ax, cx
    xor bx, bx                  ; a grow: the cut after its re-list is owed
.size:
    test bl, 40h                ; ZF, banked: a re-list IN PLACE keeps the
    jnz .done                   ; claim it has - growing is never skipped
    ; --- AL = the KB that holds AX entries (it was fmv_need) ---------------
    ; ceil(n / 32), never past DSK_NENT's 32 and never under VIEW_KB - both a
    ; shift, no divide (the reasoning and its guards are at fmv_fit's tail)
    cmp ax, DSK_NENT
    jbe .n
    mov ax, DSK_NENT
.n:
    add ax, 31
    shl ax, 1                   ; AH = AX / 32 (AX <= 1,055, so x 8 fits)
    shl ax, 1
    shl ax, 1
    mov al, ah
    cmp al, VIEW_KB             ; VIEW_KB is 1 (the %error at fmv_fit's tail),
    adc al, 0                   ; so CF = 1 for 0 alone, and 0 becomes 1
    ; --- ...and the claim made that size (it was fmv_rsz) -----------------
    ; mem_regrow: a shrink keeps the base and cannot fail; a grow extends in
    ; place or MOVES, and does not call the relocation proc - its caller is
    ; the one told (SPEC.md 66.7) - so FS_VSEG is written here, and the grow
    ; goes straight back to .again's fmv_fit, which republishes the
    ; [fm_vseg] mirror. The destination is retired above, as it must be
    cmp al, [di+FS_VKB]
    je .done                    ; that size already
    cbw                         ; AX = KB (AL <= 32)
    mov dx, [di+FS_VSEG]
    call fmv_owner              ; BX
    call mem_regrow             ; DX = its base now; AX and CX kept
    jc .done                    ; a grow refused: the claim stands as it was
    mov [di+FS_VKB], al
    mov [di+FS_VSEG], dx
    jcxz .done                  ; ...a cut, and nothing more to do
    push ax                     ; ...a grow: list again, where the first
    mov dl, [di+FS_DRV]         ; mount actually landed, with AX banked as the
    FS_CWD_LD ax, di            ; "flags": its KB is <= 32, so bit 6 - ZF's -
    jmp .again                  ; is clear and reads "navigated", which lets
                                ; that pass cut the doubling back
.done:
%endif
    jmp short fm_measure.out    ; a neighbour's kretc_di (size pass 21)

; -----------------------------------------------------------------------------
; fm_measure - fill one window's FS_FREE / FS_USED (SPEC.md 22.7)
; in:  DI = state block; the GLOBAL snapshot is this window's directory (the
;      caller has just mounted, so disk_dir / disk_nfiles / dsk_* are ours)
; out: nothing (all registers preserved)
;
; Called from fmv_load and fmv_bcast - the two places a window's listing is
; replaced - and NOT from the painter, because the free figure walks the whole
; FAT (dsk_free_clus) and the status line is drawn on every repaint. That is
; the whole design: the expensive half is read once per mount, exactly as
; often as the listing it describes.
;
; Both figures are KB and both use 0xFFFF for "not known", which the status
; line draws as '?' - a failed mount has no honest number to give and must
; not print a stale one from the volume this window used to be showing.
; -----------------------------------------------------------------------------
fm_measure:
    call kentc_di
    mov ax, 0xFFFF
%ifdef OS88_BIGVOL
    mov [di+FS_FREEH], ax       ; the sentinel is the high half here
    mov [di+FS_USEDH], ax
%else
    mov [di+FS_FREE], ax
    mov [di+FS_USED], ax
%endif
    cmp byte [di+FS_MOK], 0
    je .out                     ; no good mount: no figures, and say so

    call dsk_free_clus_x ; --- free: clusters -> KB, once per mount ---
    jc .used
%ifdef OS88_FAT32
    call dsk_is32               ; FAT32: AX:[dsk_ch] clusters, and the figure
    jne .m16                    ; is KB, not bytes - a free 4GB is past a
    mov dx, [dsk_ch]            ; dword of them (SPEC.md 19.12.7). Sectors =
    mov bl, [dsk_spc]           ; clusters x spc, under 2^32 by the 2TB
    jmp short .spc              ; ceiling (19.12.1), and spc is a power of
.x2:                            ; two the mount validated (never 0): one
    shl ax, 1                   ; doubling per bit below its set one, no
    rcl dx, 1                   ; `mul` (kern_mega size pass 3, -3)
.spc:
    shr bl, 1
    jnc .x2                     ; DX:AX = free sectors
    shr dx, 1                   ; ...and a sector is half a KB
    rcr ax, 1
    mov [di+FS_FREEH], dx       ; under 2^31: never the 0FFFFh sentinel
    jmp short .free
.m16:
%endif
%ifdef OS88_BIGVOL
    mov dh, [dsk_spc]           ; DX = spc x 256, which is at most 8000h at
    xor dl, dl                  ; the 18.2-legal spc = 128 where spc x 512
    mul dx                      ; would not fit - so DX:AX = free BYTES / 2
    shl ax, 1                   ; ...and x 2. A dword, because past 64MB
    rcl dx, 1                   ; (SPEC.md 18.7.5) a word of KB is not the
    mov [di+FS_FREEH], dx       ; figure, and two decimals need the bytes
%else
    mov dl, [dsk_spc]
    xor dh, dh
    mul dx                      ; DX:AX = free sectors
    shr ax, 1                   ; ...and a sector is half a KB (a volume caps
                                ; at 65,535 sectors here, so DX = 0)
%endif
.free:
    mov [di+FS_FREE], ax

.used:                          ; --- used: sum this folder's listed sizes ---
    ; The entry size is a DWORD (SPEC.md 19.1) and a folder's total can pass
    ; 64KB long before the volume does, so the running sum is 32-bit and only
    ; the KB it converts to is a word. Subdirectories carry size 0 by
    ; contract, so this is the bytes of the FILES at this level - it does not
    ; recurse, and nothing here reads a sector to find out what is under one.
    xor bx, bx                  ; BX:CX = running byte total (hi:lo)
    xor cx, cx
    mov dx, [di+FS_N]           ; the listing this window was just given
    xor ax, ax                  ; AX = entry index, tested at the loop's foot
    jmp short .test             ; (kernel size pass 18, -2: an empty listing
.sum:                           ; is the same compare as the last entry)
    call fmv_dient              ; SI -> the staged entry, out of THIS window's
                                ; cache (22.6.1) and not the global: fmv_load
                                ; has just retired the destination, so the
                                ; floor buffer holds another folder and
                                ; `disk_nfiles` says 0 about it. THE BORROW
                                ; AND NOT fmv_get_dir, because fmv_reload_all
                                ; calls fmv_load for every window and [fm_vp]
                                ; names whichever one acted last. AX, the
                                ; index, comes back as it went in
    add cx, [si+20]             ; size lo...
    adc bx, [si+22]             ; ...and hi, with the carry out of the low
                                ; half folded in
    inc ax
.test:
    cmp ax, dx
    jb .sum
.kb:
%ifdef OS88_BIGVOL
    mov [di+FS_USED], cx        ; the bytes themselves (SPEC.md 22.7.1): a
    mov [di+FS_USEDH], bx       ; high half of 0xFFFF would need 4GB listed
%else
    xchg ax, cx                 ; bytes -> KB: (hi:lo) >> 10, and the result
    mov dx, bx                  ; is a word because a volume caps at 32MB
    mov cx, 10
.shift:
    shr dx, 1
    rcr ax, 1
    loop .shift
    mov [di+FS_USED], ax        ; A hostile listing could sum to the sentinel
                                ; itself, 0xFFFF, and then this says "not
                                ; known" - which is exactly what the store at
                                ; the top left there, so the test that skipped
                                ; this store for it went (kernel size pass 20,
                                ; -5, and -1 for the xchg)
%endif
.out:
    jmp kretc_di                ; (fmv_load's, fmv_sync_x's and fmv_mark's
                                ; exit too: kernel size pass 21. HERE, and
                                ; not at fmv_sync_x, for kern_mega's FAT32
                                ; arms: all three reach it on every kernel)

; -----------------------------------------------------------------------------
; fmv_sync - make the global snapshot BE this window's directory (SPEC.md 22.1)
; in:  DI = state block
; out: nothing (all registers preserved)
;
; The other half of "paints read the cache, actions re-sync". Everything that
; resolves against disk_dir / disk_nfiles / [dsk_cwd] - the loader, every
; dskw_*, dsk_dotdot - has to run against the ACTING window's directory, not
; against whichever window happened to navigate last. In the common case (you
; act in the window you last moved) this is a compare and a ret; when it is
; not, it costs exactly the mount that operation would have needed anyway.
;
; The selection and the scroll position are banked across the reload, which
; fmv_load itself would clear. A sync is NOT navigation - the window is being
; re-listed at exactly the place it already was - and clearing them would
; mean that double-clicking a package in a scrolled background window
; silently scrolled it back to the top. Both are bounds-checked at every use
; (FS_SEL against FS_N, FS_SCRL by fm_clamp_scroll), so restoring an index
; that a changed directory has invalidated is harmless.
; -----------------------------------------------------------------------------
fmv_sync_x:
    call kentc_di
    call fmv_ishere
    jne .load
    ; **AND NOT [dsk_lstale]** (docs/plans/LISTING-HOME-PLAN.md 13.4). That
    ; test was here because a caller was about to resolve a directory INDEX
    ; against the global snapshot, so an EMPTY one - which a quiet mount and
    ; a deferred write both leave - had to be rebuilt first; index-against-
    ; nothing is the silent half of docs/FIELD-NOTES.md 4, measured as a
    ; double-click that launched nothing and cost no I/O doing it.
    ;
    ; **NO CALLER RESOLVES AN INDEX HERE ANY MORE.** All six were read: five
    ; of them act BY NAME in the folder they are standing in - format,
    ; compress, uncompress, mkdir/rename, rmtree - `fm_c_up` reads the
    ; WINDOW'S OWN cache through fmv_get_dir, and loader_run_x stages out of
    ; the poster's claim. So what this routine is for is STANDING, and a
    ; listing nobody reads is a mount nobody needs: keeping the test put a
    ; loud remount - the scan, the sort and one int 13h per type-1 file - in
    ; front of every delete, rename, New Folder, compress and format whenever
    ; the debt happened to be raised.
    ;
    ; **BUT STANDING STILL ASKS THE MEDIA HALF** (SPEC.md 18.9.1.2). The
    ; compare says the VOLUME is where the window stands, not that the DISK
    ; is: swap the floppy under a Disk window and New Folder wrote the new
    ; disk with the old disk's FAT and directory, and under an image mounted
    ; off that floppy (18.101.7) it wrote the image's old host LBAs. The
    ; quiet stand is free while the medium cannot have changed and a quiet
    ; mount when it might - which reads the boot sector, so a disk that is
    ; not the one mounted is re-validated or refused (dsk_mntok = 0, and
    ; every dskw_* gate answers FERR_NODISK) before anything is written
    call dsk_chdir_q_x          ; DL, AX = fmv_ishere's; CF is the gate's
    jmp short .out
.load:
    call fmv_here
%ifdef OS88_FAT32
    push word [di+FS_CWDH]      ; the asked folder's high word (19.12.3)
%endif
    mov bx, [di+FS_SEL]
    push bx
%ifdef FM_MSEL
    mov word [di+FS_SEL], FM_MKEEP  ; ...and the multi-selection is KEPT
%endif                          ; (22.27): its bands are on the glass, and a
    mov bx, [di+FS_SCRL]        ; re-list that is not navigation repaints
    call fmv_load               ; nothing - so fmv_store, told by this
    mov [di+FS_SCRL], bx        ; sentinel, leaves the bits alone
    pop bx
    mov [di+FS_SEL], bx

    ; A sync is meant to re-list the window exactly where it already was, so
    ; the caption normally needs nothing - and MUST get nothing, because we
    ; have no name to give it here and fm_settitle with SI = 0 would demote
    ; a perfectly good 'TOOLS' to 'Folder'. There is one case where the
    ; window did move: the folder was deleted under us, and the mount fell
    ; back to the root (SPEC.md 19.2). fmv_load records that in FS_CWD, so
    ; comparing it against where we asked to be is exactly the test - and
    ; then the root titles itself, which is the one caption fm_settitle can
    ; always name without help. Every OTHER path that changes FS_CWD is
    ; navigation and retitles itself with a real name.
%ifdef OS88_FAT32
    pop ax                      ; BOTH words: a folder at k*10000h that fell
    cmp ax, [di+FS_CWDH]        ; back to the root matches it in the low one
    jne .moved                  ; (AX is kretc_di's to restore)
%endif
    cmp dx, [di+FS_CWD]
    je .out
%ifdef OS88_FAT32
.moved:
%endif
%ifdef FM_MSEL
    call fm_mzero               ; ...and a multi-selection was of the folder
%endif                          ; that went: its indices name the ROOT now
    call fm_settitle0           ; (SI is kretc_di's to restore - no bank)
.out:
    jmp short fm_measure.out    ; a neighbour's kretc_di (size pass 21)

; -----------------------------------------------------------------------------
; fmv_mark - a file operation changed the CURRENT folder (SPEC.md 22.8)
; in:  nothing - [disk_drive] and [dsk_cwd] ARE the folder that changed,
;      because that is where every file API resolves a name (SPEC.md 19.2)
; out: nothing (all registers preserved)
;
; The other end of "paints read the cache, actions re-sync" (SPEC.md 22.1),
; and the half that was missing. A window's cache is rebuilt by the file
; manager's OWN operations and by nothing else, so a package writing through
; the file API changed a folder that four windows might be showing and none
; of them was told. What that cost was not a stale display but a wrong file:
; a double-click resolves a row against the cache and hands the loader a
; DIRECTORY INDEX, which is then resolved against the rebuilt globals - so a
; new name sorting ahead of the clicked one (SPEC.md 19.4) shifts every entry
; after it and the loader reads the wrong entry entirely
; (docs/FIELD-NOTES.md 4).
;
; This is called from dskw_sync (SPEC.md 18.4), the one place a successful
; file operation passes through, so no operation can be added that forgets
; it. It only ever sets a byte - the caller may hold the gfx lock, may be
; deep inside a batch, and must not be made to draw or to mount.
; -----------------------------------------------------------------------------
fmv_mark:
    call kentc_di
    call fmv_ifirst
    jc .done
.scan:
    mov di, [si+I_SPTR]
    call fmv_ishere
    jne .next
    mov byte [di+FS_DIRTY], FSD_CACHE
    cmp byte [dskw_batch], 0    ; a multi-file operation owes its own
                                ; coherence pass and pays it at the END
    jne .next                   ; (fmv_reload_all + fmv_repaint_all, 22.3),
                                ; which clears every mark it just made - so
                                ; waking the UI check here would only fire
                                ; during the replace question's PAUSE, the
                                ; one moment the operation is stopped and
                                ; waiting for the user to read the line it
                                ; is asking about
    call fm_owed                ; and otherwise the UI task owes the FRONT
                                ; window a look, and says so once (13.13):
                                ; the window a package just wrote into may be
                                ; the one under the pointer, where waiting for
                                ; a focus change would mean waiting for a
                                ; click that never comes
.next:
    call fmv_inext
    jnc .scan
.done:
    jmp short fm_measure.out    ; a neighbour's kretc_di (size pass 21)


; -----------------------------------------------------------------------------
; fm_focus - spend a Disk window's refresh debt as it comes to the front
; in:  BX = the window gaining the focus (0 = none), AL = 0 the caller draws
;      this window whole when we answer CF=1 / AL = 1 draw it here;
;      gfx lock HELD, UI task
; out: CF = 1 = it was a Disk window whose folder had changed under it and
;      its cache has been rebuilt - with AL = 0 the caller MUST now draw it
;      whole; CF = 0 = nothing was owed. All registers preserved.
;
; The second half of SPEC.md 22.8. A window that is not being looked at is
; not re-listed, because a re-list is a MOUNT and there may be four windows
; owing one; the debt is paid where it becomes visible, which is the moment
; the window comes to the front.
;
; The cache and the pixels are made current TOGETHER, and they have to be:
; a cache re-read without a repaint is the very failure this exists to stop,
; only with the stale half moved from the cache to the glass - the rows on
; screen would name one file and the hit-tester resolve another. So the
; caller says which of us is going to draw. wm_raise (SPEC.md 11.90) draws
; the window whole anyway when anything was covering it, and takes CF as
; permission to draw it whole when nothing was; the UI task's own pass has
; nobody to defer to and asks for AL = 1, where an unclipped fm_repaint is
; safe because wm_top just said nothing is on top of this window.
;
; The mount is skipped when the globals are already this folder and are a
; real listing - the common case by far, since the write that dirtied the
; window ended in a remount of the folder it wrote to (SPEC.md 18.4).
; -----------------------------------------------------------------------------
fm_focus_x:
    or bx, bx
    jz .none                    ; no front window (wm_top answers 0)
    call kentc_di
    mov ch, al                  ; bank the mode: AL is about to carry drives
    KDOOR inst_win_owner              ; DI = its instance record, 0 = unowned
    or di, di
    jz .clean
    cmp byte [di+I_KIND], KIND_FILES
    jne .clean                  ; not a Disk window: this is every other
                                ; window in the system, and it is two
                                ; compares
    mov di, [di+I_SPTR]
    mov al, [di+FS_DIRTY]
    or al, al
    jz .clean
    mov byte [di+FS_DIRTY], 0
    call fm_vp_set              ; BX = the window: everything below reads the
                                ; acting window through the published block

    ; --- WHICH DEBT? (docs/plans/LISTING-HOME-PLAN.md 13) ------------------
    ; This used to ask whether the GLOBAL snapshot happened to be this
    ; window's folder, and take it by memory copy if it was. There is no
    ; global snapshot: a mount writes into the caller's own store, so the
    ; only thing left to copy one from is another mount.
    ;
    ; So the question moved to where the answer already is. fmv_bcast hands
    ; every window on a written folder the new listing and redraws only the
    ; acting one, and it now says so - FSD_PIXELS on the siblings it filled,
    ; FSD_CACHE everywhere a listing really did go stale. A sibling coming to
    ; the front then pays NOTHING, where it used to pay a copy; only a
    ; genuinely stale cache pays the mount.
    cmp al, FSD_PIXELS
    je .drawn                   ; the cache is already this folder's
    cmp al, FSD_ICONS           ; ...and its ENTRIES are, with only the icon
    jne .relist                 ; references dangling after a shed (SPEC.md
    call fmv_icorefs            ; 25.9.5). That is repaired in place for one
    jc .relist                  ; ASSOC.DAT read; a refusal falls through to
                                ; the re-list, which settles them on its way
    call KERNEL_SEG:wm_su_stale ; ...AND THE PICTURE GOES WITH THEM (SPEC.md
    jmp short .drawn            ; 54.3.3): a new ASSOCIATION marks this debt
                                ; too, and then the raise cache holds the old
                                ; glyphs - so a raise put the bare mark back
                                ; over references that were right. fmv_store
                                ; is the re-list's copy of this call. After a
                                ; shed it costs the one raise a whole paint
.relist:
    call fmv_hload              ; it is not, so re-list where we stand -
                                ; exactly what Refresh costs (SPEC.md 22)
.drawn:
    and byte [bx+W_FLAGS+1], (~WF_STALE >> 8) & 0xFF
                                ; THE PIXELS ARE ABOUT TO DESCRIBE THE LISTING
                                ; AGAIN (SPEC.md 11.96.16.1), on BOTH arms:
                                ; AL = 1 is fm_repaint below, which clears it
                                ; too, and AL = 0 is wm_raise drawing it whole
                                ; through wm_draw_win -> fm_paint_x, which does
                                ; not and must not (a W_PAINT may be a clipped
                                ; strip). Both routes up here RAISED the bit -
                                ; fmv_store's re-list and the FSD_ICONS repair
                                ; just above - so without this the one raise
                                ; that paid the debt left the window stale for
                                ; good: never banked again, every later raise a
                                ; full repaint, until a navigation happened to
                                ; reach fm_repaint. Nothing banks this window
                                ; between here and that draw: wm_raise's own
                                ; wm_su_take is the OUTGOING window's, and
                                ; wm_dmg_mine keeps the dock's pass off it
    test ch, ch
    je .owed                    ; the caller is drawing this window
    call fm_repaint_bx          ; frontmost, so nothing is on top of it and
                                ; no clip region is needed (SPEC.md 11.3)
.owed:
    stc
    SKIPAL1                     ; mov al, imm8 over the clc: no flag written,
.clean:                         ; AL back at kretfc_di (kernel size pass 15)
    clc
.pops:
    jmp kretfc_di
.none:
    retf                        ; CF = 0: the `or` that sent us here cleared it

; -----------------------------------------------------------------------------
; fmv_bcast - push the current snapshot into every window showing it (22.1)
; in:  nothing; the globals must ALREADY be the new truth - every dskw_*
;      remounts on success (SPEC.md 18.4)
; out: nothing (all registers preserved)
;
; The acting window is included on purpose: its own cache is a listing taken
; before the write, so without this the folder it just created would not
; appear in the window that created it. Pure memory, no extra floppy I/O -
; which is what makes fixing the sibling case affordable at all.
; -----------------------------------------------------------------------------
fmv_bcast:
    call kentc_di
    ; --- THE ACTING WINDOW RE-LISTS FIRST, and the rest copy from IT ------
    ; (docs/plans/LISTING-HOME-PLAN.md 13.) This was `dsk_relist_x`: pay the
    ; floor listing's debt so the snapshot every window below adopts is a
    ; real one. There is no floor and no snapshot - a mount writes into the
    ; caller's own store - so the one listing that can be broadcast is the
    ; one the window that DID the write is about to hold.
    ;
    ; Its own reasoning survives the change word for word: if the write
    ; deferred its rebuild (SPEC.md 18.4) the thing being broadcast is an
    ; EMPTY listing, and it lands in the cache of every window on this folder
    ; including the acting one, which its caller then repaints from.
    ; Measured, before that was understood: deleting one file out of a Disk
    ; window redrew it as 'Drive B: 0 files'.
    mov di, [fm_vp]
    or di, di
    jz .done                    ; no acting window: nothing wrote, and there
                                ; is nothing to hand anybody
    call fmv_hload              ; ...into ITS store, which is the source below
    call fmv_ifirst
    jc .done
.scan:
    mov di, [si+I_SPTR]
    cmp di, [fm_vp]             ; the source itself: it has the listing, and
    je .next                    ; fm_edit_commit's caller is about to repaint
                                ; it, so its debt was settled by the fmv_load
                                ; above rather than here
    call fmv_ishere
    jne .next
    ; --- ADOPT THE ACTING WINDOW'S LISTING: still pure memory, one claim
    ; to another (it was fmv_take, this its one caller - kernel size pass
    ; 18). The memory half of a re-list, with no mount in it. **THE SOURCE
    ; MOVED** (docs/plans/LISTING-HOME-PLAN.md 13): it was the global mount
    ; snapshot, and that is gone - a mount writes into the caller's own
    ; store - so the listing a sibling adopts is the one the window that did
    ; the write is holding: [fm_vp], which the loop has already found to be
    ; neither 0 nor this window, and which nothing below writes.
    ;
    ; It is still pure memory and the copy is still fmv_store's, unchanged:
    ; this aims `dsk_dest_x` at the SOURCE window's claim, so what fmv_store
    ; reads through [dsk_dseg]/[dsk_ioff] is that claim instead of the floor.
    ; One copier, two kinds of source, and no second opinion about what a
    ; fresh cache means. BX is the source, re-read every pass: dsk_dest_x
    ; spends it, and SI is the instance walk's
    mov bx, [fm_vp]             ; the SOURCE: whoever was just re-listed
    mov dx, [bx+FS_VSEG]
    or dx, dx
    jz .tout                    ; the source has no store, so there is no
                                ; listing anywhere to hand over
%ifdef DSK_BIGDIR
    mov al, [bx+FS_VKB]         ; ...AND IT HAS TO FIT (SPEC.md 22.6.4): a
    cmp [di+FS_VKB], al         ; listing is sized to its folder, so a sibling
    jb .next                    ; holding less keeps the RE-LIST fmv_mark put
                                ; on it when the write changed this folder
    mov byte [di+FS_DIRTY], FSD_PIXELS  ; ...and with the copy, only a repaint
%endif
    mov al, [bx+FS_MOK]         ; the mount's verdict travels with the listing
    mov [di+FS_MOK], al         ; it describes, and that mount was the
                                ; source's (SPEC.md 18.4)
    mov ax, [bx+FS_N]
    mov [di+FS_N], ax
%ifdef DSK_BIGDIR
    mov bx, FV_DOFF             ; entry 0 past the source's bitmap, and AX =
    call dsk_dest_x             ; its count, which places its index
%else
    call dsk_dest_b0            ; entry 0 at the base of the source's claim
%endif
    call fmv_store              ; ...which copies it into DI's own
                                ; and the destination goes back to NOWHERE,
    call dsk_dest_0             ; for fmv_load's reason: a `.bss` word may not
                                ; name a claim across arbitrary time
    call fm_measure             ; a write moved both figures: the file that
                                ; arrived is in the folder AND off the free
                                ; list, so neither survives the copy
.tout:
%ifndef DSK_BIGDIR                      ; (on that build the copy says it, and
    mov byte [di+FS_DIRTY], FSD_PIXELS  ; only when the listing FIT). AND SAY
%endif                                  ; WHICH DEBT IS LEFT. This
                                ; sibling's CACHE is now the folder and only
                                ; its pixels are old, so fm_focus owes it a
                                ; repaint and not a mount (22.8). It used to
                                ; keep an undifferentiated 1 and pay a copy
                                ; for it; there is nothing left to copy from,
                                ; so without this it would pay a MOUNT
.next:
    call fmv_inext
    jnc .scan
.done:
    jmp short fm_open_body.kret ; a neighbour's kretc_di (size pass 21)

section .text                   ; DATA, so back to the kernel segment: cold code
                                ; reads it through DS (SPEC.md 2.6)

; --- has the file manager a refresh to spend? (SPEC.md 22.8) ----------------
; Set when a file operation marks a window (fmv_mark) and when the active
; window changes (menu_activate), read once per UI pass. It lives in .text
; with a real initialiser rather than in .bss, because menu_activate runs
; from the first wm_show of the boot and -f bin zeroes nothing.
fm_fchk:    db 0


; --- window template: {x, y, w, h, title, class} words, and the class ------
fm_tpl:     dw 110, 80, 320, 200, fm_ttl, fm_cls
                                ; the callbacks are the COLD bodies:
                                ; wm_pkgcall dispatches a kernel window into
                                ; `.cold` (SPEC.md 2.6.3), so each is a near
                                ; proc there and none has a resident thunk.
                                ; The CLASS (SPEC.md 11.104) is .text, read
                                ; by wm_hnd from segment 0 (the record's
                                ; W_CLASS is biased, 11.104.1; kern_mega's
                                ; through DS); resizable is its style
fm_cls:     dw fm_cls_end - fm_cls, WF_SIZABLE
            dw fm_paint_x, fm_onkey_x, fm_onclick_x
%ifdef KERN_BIG
            dw 0, 0, 0              ; About, wake, close
            dw fm_onup_x            ; SPEC.md 13.7/13.8.1: the two edges the
            dw 0, 0, 0              ; two header buttons fire and track on;
 %ifdef OS88UI_SBDRAG               ; resize notice, right click, negotiator
            dw fm_onup_x            ; ...AND THE SAME PROC IS THE PAUSE
 %else                              ; COMMIT'S (SPEC.md 13.10.5.4.2): a timer
            dw 0                    ; that fires mid-drag is a release with
 %endif                             ; the hand still down, and os88ui_sbdrop
            dw fm_ondrag_x          ; tells the two apart off [ui_armw]
            dw fm_onwheel_x         ; the wheel scrolls it (SPEC.md 13.18.3)
%endif
            times (WC_LAYOUT - ($-fm_cls)) / 2 dw 0
            dw WC_LIVE_INSET
fm_cls_end:
%ifdef KERN_SMALL
fdlg_cls:   dw fdlg_cls_end - fdlg_cls, WF_SIZABLE  ; THE CHOOSER'S (SPEC.md
            dw fm_paint_x, fm_onkey_x, fm_onclick_x ; 38.3): this build's
            dw 0, 0, 0              ; Disk window has no release of its own,
            dw fdlg_onup            ; so the chooser's is a class of its own
fdlg_cls_end:                       ; that fdlg_open points W_CLASS at
%endif
fm_ttl      equ fm_s_root       ; the same four bytes fm_title_set letters at
                                ; the root, and both are .text = KERNEL_SEG

fm_s_drive:  db 'Drive ', 0     ; header: "Drive " letter ":  " N " files"
fm_s_colsp:  db ':  ', 0        ; (its last three bytes are sched.inc's
                                ; sch_s_in, the stack-overflow panel's gap)
fm_s_files:  db ' files', 0
fm_s_nodisk: db 'No os8088 disk (', 0 ; + letter + ':)' - 19 chars, short
                                ; enough to clear the buttons (SPEC.md 22)
; The chevron tile (SPEC.md 22.20): an 8-wide, 3-tall cell holding a 2px-stroke
; V that is 6 wide, so COLUMNS 0 AND 7 ARE BLANK and each mark stands on its
; own with 2px of daylight either side:
;
;       .XX..XX.        6 is the narrowest a 2px-stroke V can be and still
;       ..XXXX..        close: the arms step one column in per row and meet
;       ...XX...        at the third
;
; It reached the field as a CONTINUOUS ZIGZAG - the arms ran to both edges, so
; tile N's right arm met tile N+1's left - and a wavy line is a line, which is
; the thing this hint must not read as. Separated, they are marks.
; A SET bit is white to gfx_fill_pat and a clear one black, so these read as
; the ink upside down - col 0 is bit 7.
; It is stored TWICE, and that is what makes the rotation a pointer add:
; gfx_fill_pat copies the eight bytes at [gfx_pat] and then indexes the copy
; by `y & 7`, so starting the copy k bytes into a doubled tile rotates it by
; -k, and k = -y0 & 7 is the k that lands source row 0 on the band's own top
; row. The five 0xFF rows are the ones nothing draws - WHITE and not zero,
; because a 0 byte is BLACK to that primitive and a table cleared the obvious
; way would paint the band's unused rows solid.
fm_chevtab:   db 0x99, 0xC3, 0xE7, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF
              db 0x99, 0xC3, 0xE7, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF

fm_s_refresh: db 'Refresh', 0   ; button label, 7 chars = 56 px
                                ; The context menu's 'as Icons' and 'as List'
                                ; (SPEC.md 22.15) are these two with three
                                ; bytes in front, spelled as two labels over
                                ; one `db` - fm_s_clonex's idiom - which is
                                ; why those two names live up here with the
                                ; buttons rather than with the context menu
fm_s_icons:   db 'Icons', 0     ; view-toggle labels: the view a click
fm_s_list:    db 'List', 0      ; switches TO (SPEC.md 22)

; --- the two header buttons, ONE description (SPEC.md 22.18) -----------------
; Two words per button, indexed by (id-1)*4: the minimum content width at
; which it is DRAWN, and how far its left edge sits back from [fm_rgt]. Every
; other number about them is derived - x2 is x1 + FM_BTN_W - 1, y is
; [fm_cy]+2, and the label's pen is os88ui_btn's centring rather than a
; constant that has to be recomputed whenever a caption changes length.
;
; A button that does not fit is not drawn AND not clickable, out of the one
; test, which is what "nothing invisible is ever clickable" now means here
; rather than two `cmp` pairs that happen to carry the same literal.
%ifdef KERN_BIG                 ; kern_small keeps the hand-drawn pair, so it
fm_btab:      dw 76, 67         ; would carry a table nothing reads
              dw 142, 135       ; view toggle
%endif

TOASTSTR fm_s_empty             ; status line strings, indexed by [ld_status]
TOASTSTR fm_s_dskerr, 'Disk error'
TOASTSTR fm_s_toobig, 'Too large'
TOASTSTR fm_s_ldfail, 'Load failed'
TOASTSTR fm_s_nomem, 'Out of memory'
TOASTSTR fm_s_ldver, 'Wrong os8088 version' ; LD_EVER (SPEC.md 20.2.0): said on
                                            ; EVERY build, LDDIAG or not - the
                                            ; one loader reason a user can act
                                            ; on besides memory
; **THE LOADER'S VERDICTS ARE TWO TO A USER** (kernel size pass 4, the
; owner's call): a disk error, a file that is not a package, one too large for
; a segment (image + bss over APP_MAX_SIZE - a property of the FILE, which no
; amount of RAM fixes) and an entry proc that refused are all things that
; should not happen to a normal user and all mean "this program will not
; start" - so they read `Load failed`. Only running out of memory (the
; instance table or the heap) is a different answer, because the user can do
; something about it. `make LDDIAG=1` puts the four reasons back for whoever
; is debugging one. The SAME table is the Task Manager's and the desktop
; service zone's toast (ui.inc's ui_sys_open), so there is one wording.
%ifdef LD_DIAG
TOASTSTR fm_s_badpkg, 'Bad package'
fm_stattab:   dw fm_s_empty, fm_s_dskerr, fm_s_badpkg, fm_s_toobig, fm_s_ldfail
%else
fm_stattab:   dw fm_s_empty, fm_s_ldfail, fm_s_ldfail, fm_s_ldfail, fm_s_ldfail
%endif
              dw fm_s_nomem, fm_s_ldver
LD_NSTAT      equ ($ - fm_stattab) / 2 ; LD_OK .. LD_EVER. The bound toast_say
                                ; tests, and it is DERIVED FROM THE TABLE
                                ; rather than typed beside the enum, because
                                ; the table is what an out-of-range code walks
                                ; off the end of (SPEC.md 22.9's silent ladder)

; --- FERR_* -> status line (SPEC.md 22) --------------------------------------
; Every dskw_* failure has to say something. Without this table a refused
; mkdir - name taken, disk full, write-protected media - looks exactly like
; a successful one, and for operations that touch the user's disk that is
; the worst possible outcome. Indexed by the FERR_* code; slot 0 is never
; drawn (fm_ferr = 0 means "nothing to report") and only exists so the
; index is the code. 'Disk error' is shared with the loader's table above.
TOASTSTR fm_s_enodisk, 'No disk'
TOASTSTR fm_s_ename, 'Bad name'
TOASTSTR fm_s_enoent, 'No such file'
TOASTSTR fm_s_eexist, 'Name exists'
TOASTSTR fm_s_efull, 'Disk full'
TOASTSTR fm_s_edfull, 'Folder full'
TOASTSTR fm_s_eprot, 'Protected'
TOASTSTR fm_s_ewprot, 'Write protected'
fm_errtab:    dw fm_s_empty,  fm_s_enodisk, fm_s_dskerr, fm_s_ename
              dw fm_s_enoent, fm_s_eexist,  fm_s_efull,  fm_s_edfull
              dw fm_s_eprot,  fm_s_ewprot,  fm_s_toobig
FM_NERR       equ 11            ; FERR_OK .. FERR_BIG

; -----------------------------------------------------------------------------
; osapi_ferr_text - OSAPI_FERR_TEXT: the table above, handed to a PACKAGE
;                   (SPEC.md 18.4.11)
; in:   AX = a FERR_* code
; out:  ES:SI -> its NUL text, ES = KERNEL_SEG; a code past FERR_BIG reads
;       FERR_IO's ('Disk error'), FERR_OK the empty string
; clobbers nothing else (a rare SLOT: DS = KERNEL_SEG here)
;
; A far pointer rather than a copy because OSAPI_TOAST takes ES:SI: a
; package's whole refusal is this, `xor cx, cx` and the toast, with no buffer
; of its own and no copy of these strings - which six of them carried.
; -----------------------------------------------------------------------------
osapi_ferr_text:
    push ds                     ; ES = KERNEL_SEG: the strings and the table
    pop es                      ; are .text, both kernels
    mov si, ax
    cmp si, FM_NERR             ; UNSIGNED, so a hostile code above 0x7FFF is
    jb .k                       ; the same unknown code as 11
    mov si, FERR_IO             ; an unknown code is still a disk problem
.k:
    shl si, 1
    mov si, [si+fm_errtab]
    ret

; --- the status-line input prompts (SPEC.md 22) ------------------------------
; The delete line is the ONLY thing between a command and a file that is
; gone, so it names the file, states the key that says yes and states the key
; that says no. Worst case it is 'Delete ' + 12 + 16 = 35 characters, which
; fits the default window's 38-char status line whole and truncates from the
; right - which is why the name and the yes key come before Esc.
;
; A FOLDER gets a different tail, because Delete on one now removes
; everything under it (SPEC.md 18.6) and the line is the only place that can
; say so. THAT TAIL IS TRUE ON EVERY VOLUME NOW - it was an over-promise on a
; REDIRECTED one for two milestones, where dskw_rtbody could only ever reach
; the empty-only FSV_RMDIR, and SPEC.md 62.10.7's FSV_RMTREE is what closed
; it. A driver may still decline that verb (RAMDISK.DRV does, on purpose), and
; there the refusal is honest and visible: FERR_PROT, said in this same line.
; It costs nine characters, so a maximal 12-character folder name
; overflows the default width by a few and clips the tail of 'Esc=no'; that
; is the right thing to lose, and widening the window shows it whole.
fm_s_newfld:  db 'New folder: ', 0
fm_s_saveas:  db 'Save as: ', 0   ; the Save chooser's box (SPEC.md 38.5)
fm_s_renam:   db 'Rename ', 0
fm_s_rento:   db ' to: ', 0
fm_s_reppr:   db 'Replace ', 0     ; the overwrite question (SPEC.md 22.3),
fm_s_repq:    db '?', 0             ; on TWO lines: 'Replace NAME?' and the
fm_s_repk:    db 'Enter=yes  A=all  Esc=stop', 0  ; three answers are 45
                                    ; characters together and 38 fit the
                                    ; default window, which is resizable
                                    ; SMALLER still - so the question takes
                                    ; the row above the status line for as
                                    ; long as it is up
fm_s_delpr:   db 'Delete ', 0
%ifdef FM_MSEL
fm_s_items:   db ' items', 0        ; ...'Delete 5 items?' (SPEC.md 22.27)
%endif
fm_s_delq2:   db ' +contents'       ; ...and the FOLDER form is the file's
fm_s_delq:    db '? Del=yes Esc=no', 0   ; the DELETE key, not Enter (SPEC.md
                                    ; 22): the key that asked is the key that
                                    ; answers, and it carries no ASCII, so no
                                    ; keystroke a name is made of can reach it
; **The formatter's own prompts are NOT here** (SPEC.md 2.8.6). 'Format A: as
; 720K?', its two key lines, `Insert the disk to format, then Enter`,
; `Formatted B:` and `Made 360K, not 720K` are all in FORMAT.DRV, lettered by
; the composer that went with them - so a kernel that never formats a disk
; carries none of them, and the pair that has to agree (the line naming the
; Space key, and the key) is one file rather than two.
;
; What is below is the three shapes that could not go, which are §2.8.6's own
; list: the step-0 swap prompt and its key line, up BECAUSE the image could
; not be read; the toast beside them; and the menu item further down, whose
; bar is built by the press that leads to loading.

; The DISK SWAP the module costs a one-floppy machine (SPEC.md 2.8.5). The
; formatter is a file on the system disk now, and the disk this operation is
; about is the one in the drive - so on the calibration machine, which has
; ONE, the code cannot be read at the moment it is wanted. MS-DOS charged
; exactly this for FORMAT and nobody minded, because preparing a disk already
; has a trip to the disk box in it.
;
; ONE mode with a STEP byte rather than two modes: the two lines differ only
; in their first, they are answered by the same key, and a second FS_EDIT
; value would be a second thing every ladder in this file has to know about.
fm_s_swap1:   db 'Insert the system disk in ', 0
fm_s_swapd    equ ui_s_nodisk_l ; NOT ITS OWN STRING.  The six messages that
                                ; name the system volume are all stamped with
                                ; the same byte by one dsk_bootltr loop, and
                                ; five of them are the TAIL of a longer message
                                ; with no NUL of its own.  This one is
                                ; standalone, so it is ui.inc's - which means
                                ; ui_s_nodisk_l ('A:', 0, ui.inc) MUST KEEP ITS
                                ; LABEL AND ITS BYTES; a reword of the message
                                ; around it is fine, deleting the label is not
fm_s_swapk:   db 'Enter=ready  Esc=no', 0
TOASTRUN fm_s_swapno
              db 'Format needs disk '  ; ...and this one is a TOAST, so it is
fm_s_swapnd:  db 'A:', 0        ; bounded by TOAST_MAX = 23 rather than by the
                                ; status line's width (SPEC.md 59.8): it read
                                ; `Format needs the system disk in A:` while
                                ; the strip had the menus segment to sit in.
                                ; Stamped, same rule as the two above it
TOASTEND                        ; (fm_editkey says it through fm_toast_si:
                                ; its toast_say table went in kernel size
                                ; pass 21)
; --- what the cloner leaves behind (SPEC.md 2.8.6, 22.21) --------------------
; **Its prompts are not here. They are in DISKOPS.DRV**, read out of the image
; through CS by the composer that is also in it - which is what SPEC.md 2.8.6
; is, and it is the difference between this feature costing the kernel ~200
; bytes of `.text` forever and costing it these three lines.
;
; What could NOT go, and the reason is the same each time: something reads it
; when the image is not there.
;
;   * the ERROR strings - `fm_clone_res` says them AFTER `fm_edit_end`, which
;     is what drops the image, and four of the five are the FERR_* table's
;     own anyway: the same failure said the same way (SPEC.md 22);
;   * the MENU ITEM below - the bar is built when the user PRESSES it, which
;     is the gesture that leads to loading.
TOASTSTR fm_s_clsml, 'Target too small'
TOASTSTR fm_s_notimg, 'Not a disk image' ; ...a file whose length is not one of
                                    ; the four standard floppies (SPEC.md
                                    ; 18.99.8), which is the only validation
                                    ; an exact image admits of
TOASTSTR fm_s_clsame2, 'Pick another disk' ; ...the image may not live on the
                                    ; disk it is of (SPEC.md 18.99.8)
TOASTSTR fm_s_clbusy, 'Clone already running' ; ...and a SECOND one, refused
                                    ; because the File menu is not gated on
                                    ; FS_EDIT (SPEC.md 22.21.2). It borrowed
                                    ; fm_s_nomem, which said 'Out of memory'
                                    ; and sent the user closing applications
%ifdef DISK_COUNTERS              ; a FIELD kernel says WHICH transfer
fm_clotab:    dw fm_s_empty, dsk_flstr, fm_s_ewprot, fm_s_nomem
%else                             ; failed (SPEC.md 18.99.10)
fm_clotab:    dw fm_s_empty, fm_s_dskerr, fm_s_ewprot, fm_s_nomem
%endif
              dw fm_s_enodisk, fm_s_clsml, fm_s_efull, fm_s_notimg
              dw fm_s_clsame2, fm_s_clbusy
              dw ui_s_nodisk        ; CERR_NOMOD: 'No system disk in A:',
                                    ; the letter stamped at boot (ui.inc)
fm_s_size:    db 'Size ', 0         ; ...and the resting status line, which
fm_s_free:    db '   Free ', 0      ; carries both figures (SPEC.md 22.7)
%if fm_s_free - fm_s_size != 6
  %error "fm_draw_status reaches fm_s_free as the string after fm_s_size"
%endif
fm_s_root:    db 'Disk', 0      ; window title at the root. kern_big's was the
                                ; tail of the RAM disk's resident 'Ram Disk'
                                ; (kernel size pass 13) until pass 14 took the
                                ; drivers' titles out of resident (driver.inc)
fm_s_rootf:   db 'Root '        ; (the context menu's 'Root Folder' is this
fm_s_folder:  db 'Folder', 0    ; with five bytes in front) ...and in a
                                ; folder we arrived at from
                                ; below, whose name would cost a second
                                ; mount to learn (SPEC.md 22)

; -----------------------------------------------------------------------------
; fm_menus - Locator's file-manager menu set (SPEC.md 12.2/12.3/22)
;
; AM_NAME is menu_loc_name, the SAME 'Locator' string the desktop's set
; uses: one application, two menu sets, so the bar's identity never flickers
; as windows come and go. AM_ONCMD is a real handler, which makes this the
; first KERNEL kind on ui_dispatch's .app route - see the note there.
;
; The four titles are laid out at x 112/160/208/248 and end at 327, against
; menu_relayout's [vid_clk_hx] limit of 432: 105px of slack, so no title can
; be silently dropped. Item strings do not enter that arithmetic at all.
; (SPEC.md 12.9 snapped the bar's layout to 8px cells and widened
; MENU_TITLE_PAD to 16; SPEC.md 22.15 then retired the View cell and
; shortened 'Folder' to 'Nav', which moved every number in this paragraph
; again.)
; -----------------------------------------------------------------------------
fm_s_mfile:   db 'File', 0
fm_s_medit:   db 'Edit', 0
fm_s_mnav:    db 'Nav', 0
                                ; (fm_s_mbuilt, 'Builtins', went with the
                                ; menu: SPEC.md 22.28 took the cell off this
                                ; bar and 14.8 took the menu off Locator's)

fm_s_open     equ fdlg_s_topen   ; the Standard File dialog's title, which
                                ; is the same four bytes (SPEC.md 38)
fm_s_mkdir:   db 'New Folder...', 0
fm_s_rename:  db 'Rename...', 0
fm_s_delete:  db 'Delete', 0
fm_s_compress: db 'Compress', 0 ; SPEC.md 22.22 - no ellipsis: it asks nothing
fm_s_uncomp:  db 'Uncompress', 0 ; and starts the moment it is picked, and
                                ; SPEC.md 22.23's other half says the same
%ifdef KERN_BIG
              db MENU_DIS       ; its greyed twin is the byte before it, as
                                ; Close Window's is (fm_rclick, SPEC.md 38.1)
fm_s_uncto:   db 'Uncompress To...', 0  ; SPEC.md 22.23.6 - kern_big's alone: the
                                ; join it names cannot fit kern_small's heap
%endif
fm_s_cut:     db 'Cut', 0
fm_s_copy:    db 'Copy', 0
fm_s_paste:   db 'Paste', 0
fm_s_pastin:  db 'Paste Into', 0

; The rule between Delete and Format, and the item it separates (SPEC.md
; 22.12). A rule is a MENU_DIS item and nothing cleverer: menu_hover never
; lands on one, which is exactly what a separator wants, and it costs the
; menu system no new concept. It is as wide as the widest item in the menu
; so it reads as a rule rather than as a short dash.
;
; Format has a MENU_DIS twin because whether a disk can be formatted is a
; stable, cheap fact - this window's mount failed and this volume is a
; floppy - which SPEC.md 47 rule 5 says to GREY rather than to refuse.
; fm_bar_gate does the swap on the press that opens the bar, exactly as
; ui_loc_gate does for Close Window and for its reason: nothing relays the
; bar out when a mount verdict changes.
%ifdef KERN_BIG                 ; ...as wide as 'Uncompress To...' there
fm_s_fsep:    db MENU_DIS, '----------------', 0
%else
fm_s_fsep:    db MENU_DIS, '--------------', 0
%endif
fm_s_formatx: db MENU_DIS       ; fm_s_clonex's idiom, six lines down: two
fm_s_format:  db 'Format Disk...', 0    ; labels over one `db`, so the live
                                ; label is the tail of the greyed one
; Clone's twin is the SAME BYTES with one in front of them (SPEC.md 22.21):
; a disabled item is MENU_DIS then the string, so the live label can be the
; tail of the greyed one and the pair costs fourteen bytes rather than
; twenty-eight. It is spelled as two labels over one `db` and not as
; `fm_s_clonex equ fm_s_clone-1`, so that nothing between them can be
; inserted without the arithmetic breaking visibly.
fm_s_clonex:  db MENU_DIS
fm_s_clone:   db 'Clone Disk...', 0
fm_s_wimgx:   db MENU_DIS       ; ...and the same pair for the WRITE side
fm_s_wimg:    db 'Write Image...', 0
%ifdef OS88_IMG                 ; SPEC.md 18.101.5: the Disk menu's other half
fm_s_mount:   db 'Mount Image...', 0
fm_s_umntx:   db MENU_DIS       ; greyed unless this window IS an image
fm_s_umnt:    db 'Unmount Image', 0
%endif
fm_s_refr     equ fm_s_refresh   ; the button's label and the menu item's
fm_s_up:      db 'Up One Folder', 0
fm_s_drva:    db 'Drive A:', 0
fm_s_drvb:    db 'Drive B:', 0
                                ; fm_s_aslist / fm_s_asicon / fm_s_rootf are
                                ; heads on strings defined above: SPEC.md
                                ; 22.15 retired the View cell, so the context
                                ; menu is the surface a one-button machine
                                ; reaches these by, and the labels are the
                                ; button captions with a word in front
fm_s_opennew: db 'Open in '
fm_s_newwin:  db 'New Window', 0

; SPEC.md 22.28: File is what acts on the SELECTION or the folder, and the
; whole-volume commands went to a Disk menu of their own - File was full on
; kern_big (11 of MENU_POPMAX's 11) and Mount Image had nowhere to go.
fm_items_file:
    dw fm_s_open, fm_s_mkdir, fm_s_rename, fm_s_delete
    dw fm_s_fsep                ; the selection's verbs, then what it is MADE
    dw fm_s_compress, fm_s_uncomp ; into
%ifdef KERN_BIG
    dw fm_s_uncto               ; SPEC.md 22.23.6, with the pair it belongs to
FM_NFILE    equ 8
%else
FM_NFILE    equ 7
%endif
FM_ICOMP    equ 5               ; the compression pair (SPEC.md 22.22/22.23),
FM_IUNCOMP  equ 6               ; written down because tests/lzcomp.py picks
                                ; both by index and reads these rather than
                                ; carrying a copy of the number
fm_items_disk:
    dw fm_s_format              ; fm_bar_gate rewrites these three words, and
    dw fm_s_clone, fm_s_wimg    ; Unmount's
%ifdef OS88_IMG
    dw fm_s_fsep, fm_s_mount, fm_s_umnt
FM_IUMNT    equ 5
FM_NDISK    equ 6
%else
FM_NDISK    equ 3
%endif
FM_IFMT     equ 0               ; ...at these item indices of the DISK menu,
FM_ICLONE   equ 1               ; written down once rather than counted at the
FM_IWIMG    equ 2               ; store: tests/diskclone.py and tests/modstr.py
                                ; read them with a regex
fm_items_edit:
    dw fm_s_cut, fm_s_copy, fm_s_paste
fm_items_nav:
    dw fm_s_newwin, fm_s_opennew
    dw fm_s_refr, fm_s_up, fm_s_rootf, fm_s_drva, fm_s_drvb

fm_menus:
    dw menu_loc_name            ; AM_NAME: still 'Locator' (SPEC.md 12.3)
    dw fm_oncmd_x               ; AM_ONCMD: our own handler - the cold
                                ; body, like fm_tpl's three above
    dw 4                        ; AM_COUNT, both builds (SPEC.md 22.28): no
                                ; Builtins cell any more - a Disk window is a
                                ; program of its own and Builtins is the
                                ; DESKTOP's - and one cell left spare. NOR A
                                ; STICKY APPS CELL, for the same reason
                                ; (SPEC.md 22.28.1): the desktop's widgets are
                                ; the desktop's menu, menu_loc_set's alone
    dw fm_s_mfile, fm_items_file, FM_NFILE  ; 'Close Window' retired: the app-name
                                        ; cell carries Close now (SPEC.md
                                        ; 12.7), and a Disk window OWNS that
                                        ; cell - unlike the bare desktop,
                                        ; where [menu_win] is 0, no cell
                                        ; exists and Locator's own File menu
                                        ; keeps its Close Window as the only
                                        ; way to close from the bar
    dw fm_s_medit, fm_items_edit, 3      ; Cut/Copy/Paste were File's until
                                        ; SPEC.md 22.12 needed a sixth item
                                        ; there. Their own menu is where
                                        ; every other application in this
                                        ; tree - and the system this one is
                                        ; modelled on - has always put them
    dw fm_s_mnav, fm_items_nav, 7       ; 'Folder' until SPEC.md 22.15: the
                                        ; menu is where you GO, and the word
                                        ; also named the object three of the
                                        ; File menu's items act ON
    dw fm_s_root, fm_items_disk, FM_NDISK   ; 'Disk' - the root title's own
                                        ; four bytes (SPEC.md 22.28)
section .cold                   ; ...and back to cold code


; -----------------------------------------------------------------------------
; files_open - CMD_FILES dispatch entry (ui.inc); no lock held on entry
; in:  nothing
; out: nothing
; clobbers: nothing (flags only)
; Opens where the volume already is - ([disk_drive], [dsk_cwd]) - and lets
; fm_choose decide whether that means fronting a window, creating one, or
; moving one (SPEC.md 22.1).
; -----------------------------------------------------------------------------
files_open_x:
    call kentc_di
%ifdef OS88_FAT32
    mov ax, [dsk_cwd+2]         ; DX:[dsk_ch]
    mov [dsk_ch], ax
%endif
    mov al, [disk_drive]
    mov dx, [dsk_cwd]
    jmp short fm_open_body      ; files_open_drive's body and its epilogue

; -----------------------------------------------------------------------------
; files_open_drive - show a drive's top level in a file-manager window
; in:  AL = drive (0 = A:, 1 = B:); no lock held on entry
; out: nothing
; clobbers: nothing (flags only)
; Callers: CMD_FILES dispatch (via files_open) and desk_click (SPEC.md 26).
;
; A drive icon always means that drive's ROOT. It no longer mounts
; unconditionally: an existing window already showing that root is fronted
; instead, which is the "one window per place" rule the Finder has - and
; Refresh, one click away, is still the disk-swap answer it always was.
; -----------------------------------------------------------------------------
files_open_drive_x:
    call kentc_di
    xor dx, dx
%ifdef OS88_FAT32
    mov [dsk_ch], dx            ; a drive's ROOT
%endif
fm_open_body:
    xor si, si                  ; no name known: the title derives (SPEC 22)
    call fm_choose
.kret:                          ; (fmv_bcast's exit too)
    jmp kretc_di

; -----------------------------------------------------------------------------
; fm_choose - front, create, or move a window onto a directory (SPEC.md 22.1)
; in:  AL = drive, DX = first cluster (0 = root), SI = a NUL display name or
;      0 to derive one; NO gfx lock held, UI task
; out: nothing; clobbers AX, BX, CX, SI, DI (the callers save them)
;
; Three outcomes and no failure path: already open there, so front it; room
; for another, so seed and launch; or at the cap, in which case the
; frontmost file-manager window goes there instead. A dialog saying "too
; many windows" would be the only alternative and it would be useless -
; there is exactly one thing the user could do about it.
; -----------------------------------------------------------------------------
fm_choose:
    push ax                     ; already showing (AL, DX)? THE WALK IS
    push si                     ; WRITTEN HERE, its one caller's: it was
    call fmv_ifirst             ; fm_find_view, and the call, its `ret` and
    jc .seen                    ; its `jmp` to the pops went (kernel size
.scan:                          ; pass 17). AL, DX and SI are fm_seed's below
    mov di, [si+I_SPTR]
    cmp al, [di+FS_DRV]
    jne .next
    cmp dx, [di+FS_CWD]
    FS_CWD_CMPH di
    mov di, si                  ; the record, not the block: I_WIN and
    je .seen                    ; I_FLAGS below (CF = 0: EQUAL; `mov` keeps it)
.next:
    call fmv_inext
    jnc .scan                   ; ...and CF = 1 both ways out: the `jc` and
.seen:                          ; the `jnc` falling through
    pop si
    pop ax
    jc .notopen
    call ct_cw_gfx_lock         ; front + un-minimize, exactly as app_launch's
%ifdef WM_ANIM                  ; own at-cap path does (SPEC.md 29.4)
    KDOOR inst_unmin                ; ...and SPEC.md 11.100.3's other half
%else
    and byte [di+I_FLAGS], 0xFE
%endif
    mov bx, [di+I_WIN]
    KDOOR wm_show
    jmp short .unlock           ; (one near jump to the thunk: pass 21, -1)
.notopen:
    call fm_count               ; CX = live file-manager instances
    cmp cx, FM_MAXWIN
    jae .inplace
    call fm_seed                ; park the target for fm_kinit
    mov al, KIND_FILES
    KDOOR app_launch              ; was a tail jmp; it takes its own locks
    ret                             ; (the far shim cannot be jumped through)
.inplace:
    call ct_cw_gfx_lock
    ; BX = the frontmost VISIBLE file-manager window. "Is this a file-manager
    ; window" is the W_MENUS test, not an instance walk: fm_kinit is the only
    ; thing in the kernel that ever stores fm_menus, so the comparison is
    ; exact and costs one word. Written here, its one caller's (it was
    ; fm_front_win; CX is fm_count's and nothing below reads it - kernel size
    ; pass 17)
    push ax
    push si
    mov al, [wm_zn]             ; CX = the count: [wm_zn] <= MAX_WIN, so `cbw`
    cbw                         ; zero-extends it, and AX is banked (kernel
    xchg ax, cx                 ; size pass 21, -1: wm_top's form)
    mov si, wm_zord
    add si, cx
    jcxz .nofront
.znext:
    dec si                      ; front to back (SPEC.md 11)
    mov al, [si]
    KDOOR wm_idx2ptr              ; BX = window ptr
    test byte [bx+W_FLAGS], 2   ; visible?
    jz .zcont
    cmp word [bx+W_MENUS], fm_menus
    je .front                   ; CF = 0: the `cmp` was EQUAL
.zcont:
    loop .znext
.nofront:
    stc
.front:
    pop si
    pop ax
    jc .unlock                  ; every window minimized: nothing to move
    call fm_vp_set
    call fmv_load               ; AL = drive, DX = cwd, DI = block
%ifdef KERN_BIG
    call fm_pthseed             ; this window is being MOVED to a folder it
%endif                          ; did not walk to, so its path starts here -
                                ; a fragment, exactly as fm_kinit's seed is.
                                ; BX, the window `mov si, bx` wants, is kept
    call fm_settitle            ; SI = the name, still untouched
    call fm_repaint_bx
.unlock:
    jmp ct_cw_gfx_unlock

; -----------------------------------------------------------------------------
; fm_count - file-manager instances in use
; in:  nothing
; out: CX = the count; all other registers preserved
; Counts I_STATE != 0, dying instances included, because that is exactly what
; app_launch's cap check counts: seeding a launch that then fronts an
; existing window would silently drop the seed.
; -----------------------------------------------------------------------------
fm_count:
    push si
    xor cx, cx
    mov si, inst_tab
.scan:
    cmp byte [si+I_STATE], 0
    je .next
    cmp byte [si+I_KIND], KIND_FILES
    jne .next
    inc cx
.next:
    add si, I_RECSZ             ; bounded by the address, not a count in DX
    cmp si, inst_tab + INST_MAX*I_RECSZ ; (kernel size pass 17)
    jb .scan
                                ; (the Standard File chooser is counted too,
                                ; and need not be excused: while it is up
                                ; it is MODAL, so the only route here is its
                                ; own Open in New Window - which fm_newwin
                                ; refuses first. SPEC.md 38.1)
    pop si
    ret

; -----------------------------------------------------------------------------
; fm_bar_gate - point Format Disk... at its live or disabled string, just
;               before the bar can drop a menu (SPEC.md 22.12, 47 rule 5)
; in:  nothing; [menu_win] names whoever owns the bar
; out: nothing (all registers preserved)
;
; ui_loc_gate's twin, called from the same place and for exactly its reason:
; nothing relays the bar out when a window's mount verdict changes -
; menu_check hands OWNERSHIP over, but a set's item list is static and would
; keep whatever it last held. So the swap happens on the press that opens the
; bar, where one window is relevant and the answer is two compares.
;
; It runs on every application's press, not only a Disk window's, and that is
; deliberate rather than sloppy: the default is the DISABLED string, so a bar
; owned by anything else leaves the item greyed, which is what fm_items_file
; should carry when no Disk window is looking at an unformatted disk. Getting
; here with the live string left over from a window that has since closed is
; the failure this ordering exists to make impossible.
;
; NOT called before a context menu (SPEC.md 12.4): Format is not on one. If
; it ever is, this is the routine to call there too - and the descriptor note
; above fm_ctx_file is the argument for why that is allowed.
;
; KERN_BIG ONLY: its one caller, ui_task's bar press, is `%ifndef KERN_SMALL`
; (kern_small has no Format item to point anywhere), so the small build
; carried 64 bytes of `.cold` nothing reached (kernel size pass 13)
; -----------------------------------------------------------------------------
%ifndef KERN_SMALL
fm_bar_gate_x:
    call kentc_di
    mov ax, fm_s_formatx        ; greyed unless every test below passes -
                                ; and Clone follows Format exactly, off ONE
                                ; predicate, so the two can never disagree
                                ; about one disk (SPEC.md 22.21)
%ifdef OS88_IMG
    mov dx, fm_s_umntx          ; ...and Unmount Image off its own: is THIS
%endif                          ; window an image's volume (SPEC.md 18.101.5)
    mov bx, [menu_win]
    or bx, bx
    jz .set                     ; Locator owns the bar: no window, no disk
    cmp word [bx+W_MENUS], fm_menus
    jne .set                    ; not a Disk window (fm_choose's test, and
                                ; exact for its reason - fm_kinit is the only
                                ; thing that ever stores fm_menus)
    KDOOR inst_win_owner                ; DI = its instance record
    or di, di
    jz .set
    mov di, [di+I_SPTR]
    call fm_fmt_ok
%ifdef OS88_IMG
    jnc .live
    jnz .set                    ; a no, and not an image's volume...
    inc dx                      ; ...or an image's: Unmount Image's live
    jmp short .set              ; string, past its MENU_DIS
.live:
%else
    jc .set
%endif
    mov ax, fm_s_format
.set:
%ifdef OS88_IMG
    mov [fm_items_disk + FM_IUMNT*2], dx
%endif
    mov [fm_items_disk + FM_IFMT*2], ax
    sub ax, fm_s_format         ; 0 live, -1 greyed: each greyed twin is the
    mov di, ax                  ; MENU_DIS byte before its string, so Clone
    add ax, fm_s_clone          ; and Write Image take the same step off their
    mov [fm_items_disk + FM_ICLONE*2], ax ; own live strings
    add di, fm_s_wimg
    mov [fm_items_disk + FM_IWIMG*2], di
    jmp kretfc_di
%if fm_s_formatx + 1 != fm_s_format || fm_s_clonex + 1 != fm_s_clone || fm_s_wimgx + 1 != fm_s_wimg
  %error "fm_bar_gate_x steps Clone and Write Image off Format's greying: each twin is the byte before"
%endif
%ifdef OS88_IMG
  %if fm_s_umntx + 1 != fm_s_umnt
    %error "fm_bar_gate_x lives Unmount Image with one inc"
  %endif
%endif
%endif                          ; KERN_SMALL

; -----------------------------------------------------------------------------
; fm_ncpy - copy a NUL string into a bounded field, always NUL-terminated
; in:  SI -> the string, DI -> the field, CX = the most characters it holds
; out: DI ONE PAST the stored NUL on the early-NUL path (the `inc di` runs
;      before the test), at the bound otherwise - which is what all five sites
;      it replaces already did, and none of them reads DI afterwards. AX and
;      CX clobbered
;
; lodsb needs DF=0, which SPEC.md 1 guarantees. NOT dsk_ncopy: that is a FLAT
; COUNTED move and this stops at a NUL, which is a different question and
; deliberately a different name.
; -----------------------------------------------------------------------------
fm_ncpy:
.c:
    lodsb
    mov [di], al
    inc di
    or al, al
    jz .d
    loop .c
.t:
    mov byte [di], 0
.d:
    ret

; -----------------------------------------------------------------------------
; fm_ncpye - fm_ncpy with the SOURCE in ES:SI (module internal)
; in:  ES:SI -> the string, DI -> the field in DS, CX = the most it holds,
;      CX >= 1 (a bare `loop` walks 65,536 bytes at CX = 0)
; out: exactly fm_ncpy's: DI one past the stored NUL on the early-NUL path,
;      at the bound otherwise; AX and CX clobbered
;
; It cannot be fm_ncpy with DS swapped to the source: `mov [di], al` writes
; through DS and the field would land in the DRIVER's own image instead of
; the kernel's. One `es` prefix on the lodsb is the whole difference, and the
; terminator and the ret are fm_ncpy's own, shared six lines up - so an edit
; to fm_ncpy's tail is an edit to this one's.
;
; ONE caller now, in .cold like this one: osapi_drv_dlg_x's default file
; name (SPEC.md 51), a driver-supplied name staged into a kernel field - and
; that caller is kern_big's, so this is too (kern_small's slot is a refusing
; stub with no body; kernel size pass 13). drv_cp_name_x was the second.
; -----------------------------------------------------------------------------
%ifdef KERN_BIG
fm_ncpye:
.c:
    es lodsb
    mov [di], al
    inc di
    or al, al
    jz fm_ncpy.d
    loop .c
    jmp short fm_ncpy.t
%endif

; -----------------------------------------------------------------------------
; fm_seed - park a target directory for the next fm_kinit (SPEC.md 22.1)
; in:  AL = drive, DX = first cluster, SI = a NUL display name or 0
; out: nothing (all registers preserved)
;
; app_launch has no argument channel, so the target rides in .bss between the
; request and the KD_INIT that consumes it. The NAME is COPIED rather than
; pointed at: the only caller that has one (Open in New Window) posts its
; launch from under the gfx lock and then repaints, and that repaint reuses
; fm_name for every row it draws.
; -----------------------------------------------------------------------------
fm_seed:
    call kentc_di
    mov [fm_seed_drv], al
    mov [fm_seed_cwd], dx
%ifdef OS88_FAT32
    mov ax, [dsk_ch]            ; (AX is fm_ncpy's below anyway: the KENT
    mov [fm_seed_cwh], ax       ; frame gives it back)
%endif
    mov [fm_seed_nam], si       ; 0 for no name - and a name's pointer is
    or si, si                   ; replaced below (kernel size pass 17, -2)
    jz .out
    mov di, fm_snam
    mov [fm_seed_nam], di
    mov cx, 16
    call fm_ncpy                ; DF=0 per SPEC.md 1
.out:
    jmp kretc_di

; (files_refresh - a bare wm_paint_all under its own lock, after a load
; attempt - is RETIRED too, SPEC.md 22.17.1: nothing a load leaves behind is
; owed a whole-screen repaint.)

; -----------------------------------------------------------------------------
; files_poster and fm_win_of are RETIRED (SPEC.md 22.17)
;
; They were the two ends of one word. A Disk window that posted a load drew
; 'Loading...' in its status line, so the load finishing owed that window one
; line back: files_poster armed a clip region on it, called fm_status_only and
; unlocked, and fm_win_of was the wm_zord walk that turned [ld_pwin] - a STATE
; BLOCK, not a window - into something to aim at.
;
; The word itself was the wrong report in the wrong place. SPEC.md 12.8's
; file-activity widget sits in the MENU BAR and reports the read while it is
; happening, for every reader in the machine; this one said only that
; something had been posted, only in the window that posted it, and only while
; that window was still on screen to be looked at. So the rung went, and with
; nothing left to correct there is nothing for these two to do: posting a load
; and finishing one now draw no pixel of this window at all.
;
; Three earlier fixes were about this routine and two of them are answered by
; its ABSENCE rather than by any code - the reordering that paid it before
; wm_show (22.17), and 11.96.9.1's dropped raise cache, which was this arming
; wm_clip_set on a window the newly launched one was already covering. The
; third is not, and must not be taken out with them: fm_stat_line's opaque
; font_run (22.13.1) is how the line stops FLICKERING, and every editor prompt
; this window puts up is still owed that.
;
; The one duty that had to go somewhere was fm_title_flush, which this spent
; before arming the clip. It goes nowhere: [fm_tdirty] is a POINTER to the
; window owing a caption precisely so it can be spent by whoever repaints
; next, and the single path that can set one here (fmv_sync's folder-vanished
; mount, SPEC.md 19.2) has also replaced the whole listing - so fmv_store has
; raised WF_STALE, the raise cache refuses to restore it, and the next raise
; is a full fm_repaint, which is where the flush lives.
; -----------------------------------------------------------------------------

; -----------------------------------------------------------------------------
; fm_layout - derive every layout value from the live window record
; in:  BX = window ptr
; out: nothing (all registers preserved); fills the fm_* layout scratch
;      below and clamps fm_scroll into range (SPEC.md 22 "Live layout"):
;        fm_cx/fm_cy    content origin (absolute)
;        fm_cw          content width
;        fm_rgt         content right column, absolute, inclusive
;        fm_staty       status line text top, content-relative
;        fm_listb       first row BELOW the row area, content-relative
;        fm_fit         whole rows that fit (0 = row area omitted)
;        fm_cols        grid columns (1 in list view)
;        fm_total       total rows (entries, or grid rows)
;        fm_nch         list-view name chars that fit
;
; It ALSO publishes the acting window (fm_vp_set) and mirrors the eight
; per-window fields the painter and the hit-tester read on their hot paths
; into fm_l* scratch. That is not a convenience: fm_draw_core uses AX, BX,
; CX, DX, SI, DI and BP - BP is the row-band cursor - and has no register
; left to carry a state-block pointer through 400 lines. The mirrors are
; read-only snapshots refreshed here; fm_lscr is the one that is written,
; and fm_clamp_scroll is the one place it is written BACK.
; -----------------------------------------------------------------------------
fm_slayout:                     ; ...with the window in SI, the callback's
    mov bx, si                  ; own register - five callers' first line
fm_layout:
    call kentc_di

    call fm_vp_set              ; BX = window ptr -> [fm_vp]/[fm_vseg]
    mov al, FDH_ARM             ; a Save chooser idle between prompts is
    call fdlg_hook              ; typing its name again (SPEC.md 38.5) -
                                ; BEFORE FS_EDIT is mirrored just below
    push es                     ; THE MIRRORS ARE THE BLOCK'S OWN FIRST
    push ds                     ; FM_LREC bytes, copied whole (kernel size
    pop es                      ; pass 9): fm_lrec IS that prefix, and each
    mov si, di                  ; fm_l* name is an offset into it, so the
    mov di, fm_lrec             ; eight loads and stores this was are one
    mov cx, FM_LREC             ; string move. SI/DI/CX are banked, and
    rep movsb                   ; nothing below wants the block pointer
                                ; (DF=0 per SPEC.md 1). ES STAYS DS to the
                                ; end: the geometry below goes out by stosw

    call ct_cw_wm_content         ; AX = content left, DX = content top
    mov di, fm_cx               ; THE GEOMETRY IS STORED IN ADDRESS ORDER,
    stosw                       ; fm_cx through fm_nch, so every store below
    xchg ax, dx                 ; is a stosw (the %if after the .bss block
    stosw                       ; pins the order) - fm_cx, then fm_cy
    mov ax, [bx+W_W]
    dec ax
    dec ax
    cmp bx, [fdlg_win]          ; the chooser's button column is to the
    jne .cwnch                  ; RIGHT of everything this lays out
    sub ax, FM_CHCOLW           ; (SPEC.md 38.3)
.cwnch:
    stosw                       ; fm_cw = W_W - 2
    add dx, ax
    dec dx                      ; DX = fm_rgt, content right, absolute inclusive
    mov ax, [bx+W_H]
    sub ax, [bx+W_TITLEH]
    dec ax                      ; AX = the content height, down to the bottom
    xchg ax, dx                 ; frame line - which only fm_staty below is
    stosw                       ; made of, so it is not kept (fm_ch was a
    xchg ax, dx                 ; word nothing read: size pass vsp1) - fm_rgt
    sub ax, FM_STAT_UP
    stosw                       ; fm_staty: status line pinned above the bottom
    sub ax, FM_EDGE_H
    stosw                       ; fm_listb: row area ends here - and FM_STAT_UP and
                                ; FM_EDGE_H sum to the 19 this always was, so
                                ; fm_fit below is untouched

    ; fit = (listb - 22) / row_h, 0 when the window is too short
    sub ax, FM_ROW_Y0
    jg .roompos
    xor ax, ax                  ; ...which divides to 0 as well
.roompos:
    call fm_rowdiv
    stosw                       ; fm_fit

    ; cols = 1 (list) or max(1, (cw-16)/FMI_CELL_W) (icons) - the constant and
    ; not a literal, because it moved 78 -> 80 (SPEC.md 22.11.1.1) and this
    ; comment said 78 for as long as it was true. The icon arm is that max as
    ; 1 + max(0, cw-16-FMI_CELL_W)/FMI_CELL_W - the same quotient (x/80 is
    ; (x-80)/80 + 1 from x = 80 up, and 1 below it), with the floor as one
    ; clamp to 0 rather than two tests for 1 (kernel size pass 21, -4). The
    ; list arm is untouched. CX and DX are kretc_di's: fm_div80 spends them
    mov ax, 1
    call fm_isicon
    je .cols
    mov ax, [fm_cw]
    sub ax, 16 + FMI_CELL_W
    jge .colsq
    xor ax, ax                  ; under one cell's width: 0, so the 1 below
.colsq:
    call fm_div80
    inc ax
.cols:
    stosw                       ; fm_cols

    ; total rows = ceil(nfiles / cols) - which is nfiles in the list, whose
    ; cols is the 1 stored just above, so neither view needs a test
    mov ax, [fm_lnf]
    add ax, [fm_cols]
    dec ax
    xor dx, dx
    div word [fm_cols]
    stosw                       ; fm_total

    ; list-view name budget: (cw - 96)/8 chars, clamped 0..16 (the name
    ; column must stop short of the size column, SPEC.md 22)
    mov ax, [fm_cw]
%ifdef OS88_BIGVOL
    sub ax, 124                 ; 124 on this build: the size column is up to
                                ; NINE cells here - `10239.99K`, SPEC.md
                                ; 22.7.1 - and starts at cw-92, so the name
                                ; stops at cw-92 and never under it. Only a
                                ; window under 220px of content loses a
                                ; character of an 8.3 name to it
%else
    sub ax, 96                  ; 96, not 88: the name pen moved 24 -> 32 with
                                ; the icon, and this is what keeps the column's
                                ; RIGHT edge where it was - cw-64 either way,
                                ; so the size column's clearance is unchanged
                                ; and the only loss is one character on a
                                ; window narrower than 184px of content, where
                                ; an 8.3 name is already being truncated
%endif
    call fm_cells               ; whole cells, 0 for none (its clamp at
    cmp ax, 16                  ; FM_HDRMAX-1 is above this one)
    jbe .nch
    mov ax, 16
.nch:
    stosw                       ; fm_nch
    pop es

    call fm_clamp_scroll        ; a shrink-resize self-heals here

    jmp kretc_di

%ifdef KERN_BIG
; -----------------------------------------------------------------------------
; fm_brect - one header button's rectangle (SPEC.md 22.18)
; in:  AL = FM_BREFRESH or FM_BVIEW, or a chooser column id; fm_layout has run
; out: CF = 1 and nothing written if that button is too narrow to be drawn -
;      or is a column id and this window is not the chooser; CF = 0 and
;      os88ui_krect = its ABSOLUTE inclusive rect. AX and SI clobbered: for
;      a column id SI = its label and DI = its OS88UI_* flags (fm_btn1's two),
;      for a header button SI is spent; every other register preserved
;
; THE single description. The painter had one arithmetic (measured back from
; [fm_rgt], absolute) and the hit test another (measured forward from
; [fm_cw], content-relative), for one rectangle - and the width test that
; decides whether a button exists at all was written out twice in each. This
; is both, once, and a caller cannot ask about a button that is not there
; without being told so in CF.
;
; os88ui_krect is the kernel's shared staging rect and is safe here for
; os88ui_armw's reason (SPEC.md 13.8.3): every user of it is the UI task under
; the gfx lock, and nothing in a dispatch path re-enters.
; -----------------------------------------------------------------------------
fm_brect:
    cmp al, FM_BVIEW            ; the chooser's column is placed by fdlg.inc,
    jbe .hdr                    ; for both builds alike (SPEC.md 38.3) - and
    mov ah, al                  ; through its ONE door, because on kern_small
    mov al, FDH_RECT            ; that file is an image (SPEC.md 38.9). The
    call fdlg_hook              ; hook's CF=1 is "the chooser took it", which
    cmc                         ; is this routine's CF=0 - so a window that
    ret                         ; is not the chooser has no column at all
.hdr:                            ; NO BANK (kernel size pass 18, -4): BX is
                                ; never written here, and SI is the column
                                ; arm's output already - both callers, fm_bhit
                                ; (banks SI) and fm_btn1 (the ladder), keep it
    dec al
    cbw                         ; (an id is 1..FM_BDRIVE: kernel size pass 17)
    mov si, ax
    shl si, 1
    shl si, 1                   ; SI = (id-1) * 4: two words a row
    mov ax, [fm_cw]
    cmp ax, [fm_btab+si]
    jl .no                      ; too narrow: not drawn, so not clickable
    mov ax, [fm_rgt]
    sub ax, [fm_btab+si+2]
    mov [os88ui_krect+0], ax
    add ax, FM_BTN_W-1
    mov [os88ui_krect+4], ax
    mov ax, [fm_cy]
    inc ax
    inc ax
    mov [os88ui_krect+2], ax
    add ax, FM_BTN_H-1
    mov [os88ui_krect+6], ax
    CLC_OR_STC .no              ; (kernel size pass 15: both callers' `jc`)
    ret

; -----------------------------------------------------------------------------
; fm_bhit - which header button is this point in? (SPEC.md 22.18)
; in:  CX = x, DX = y, ABSOLUTE; fm_layout has run
; out: AL = FM_BREFRESH, FM_BVIEW or 0; AH clobbered, everything else kept
;
; Absolute because a release can land anywhere on the screen (SPEC.md 13.7)
; and the two edges have nothing content-relative to hand over; the click
; path banks the absolute point in [fm_pressx]/[fm_pressy] before it converts,
; for the drag's sake, so it has one to give.
; -----------------------------------------------------------------------------
fm_bhit:
    push bx
    push si                     ; a column id's fm_brect answers its label
    push di                     ; in these two as well
    mov ax, FM_BDRIVE << 8 | FM_BREFRESH ; AH = the last id to try: a window
.try:                           ; that is not the chooser has no column, and
                                ; fm_brect says so
    push ax
    call fm_brect
    pop ax
    jc .next
    mov bx, os88ui_krect
    call os88ui_bhit            ; a near call: this file and os88ui.inc are
    jnc .out                    ; both .cold, one segment (SPEC.md 2.6)
.next:
    inc al
    cmp al, ah
    jbe .try
    xor al, al
.out:
    pop di
    pop si
    pop bx
    ret

; -----------------------------------------------------------------------------
; fm_btn1 - draw one header button, pressed or upright (SPEC.md 22.18)
; in:  AL = FM_BREFRESH or FM_BVIEW; fm_layout has run; gfx lock held
; out: nothing (all registers preserved)
;
; The painter and the down-state redraw are the same routine, so a control
; cannot look one way when the page draws it and another way when an edge
; does. Neither button ever greys - Refresh is always available and so is
; changing the view - so there is no OS88UI_DIS here and no predicate to
; share (SPEC.md 47 rule 3 has nothing to say about a control that cannot
; refuse).
; -----------------------------------------------------------------------------
fm_btn1:
    call kentc_di               ; KENT: push ax..di





    push ax                     ; fm_brect EATS AX - it is the one register it
    call fm_brect               ; documents clobbering, and the id is needed
    pop ax                      ; twice more below. (pop leaves CF alone)
    jc .out                     ; too narrow, or no such column: not drawn
    cmp al, FM_BVIEW
    ja .dn                      ; the chooser's column: fm_brect has put its
                                ; label, default and greying in SI and DI
                                ; (SPEC.md 38.3)
    mov si, fm_s_refresh
    cmp al, FM_BREFRESH
    je .lbl
    mov si, fm_s_icons          ; the view a click switches TO (SPEC.md 22)
    call fm_isicon
    je .lbl
    mov si, fm_s_list
.lbl:
    mov di, OS88UI_FILL         ; the ground behind it is the content's white
                                ; on a full paint and a PRESSED button on a
                                ; release, and only the fill covers both
.dn:
    cmp al, FM_BGO              ; the chooser's default: its flags as DRAWN,
    jne .ndef                   ; which FDH_SEL's edge test reads (SPEC.md
    mov [fdlg_gdis], di         ; 38.8)
.ndef:
    ; IS IT THE ONE DRAWN PRESSED, IN THIS WINDOW? TWO tests, because there
    ; can be four Disk windows (SPEC.md 22) and the byte is one: without the
    ; second, a press in one window would draw the same button pressed in
    ; every other one that happened to repaint - which a damage repaint behind
    ; a drag can easily do. (It was fm_isdown, written here at its one call -
    ; kernel size pass 14: BX is reloaded below, so it needs no bank)
    mov bx, [fm_vp]
    cmp bx, [fm_dvp]
    jne .draw
    cmp al, [fm_dbtn]
    jne .draw
    or di, OS88UI_DOWN
.draw:
    mov bx, os88ui_krect
    call os88ui_kbtn
.out:
    jmp kretc_di

; -----------------------------------------------------------------------------
; fm_setdown - AL becomes the button drawn pressed (0 = none), and it DRAWS
; in:  AL = a button id or 0; fm_layout has run; gfx lock held
; out: nothing (all registers preserved)
;
; [fm_dbtn]/[fm_dvp]'s one writer, and it redraws only what CHANGED - the
; button being let go and the one being taken, never the header, the rows or
; the status line. A pointer moving inside the button it pressed therefore
; costs two compares and no pixels, which is what makes an edge arriving per
; mouse packet affordable at all (SPEC.md 13.8.1).
; -----------------------------------------------------------------------------
fm_setdown:
    push ax
    push bx
    mov bx, [fm_vp]
    cmp al, [fm_dbtn]
    jne .move
    cmp bx, [fm_dvp]
    je .out                     ; same button, same window: nothing moved
.move:
    push ax
    xchg al, [fm_dbtn]          ; ...the one being let go, upright again -
    or al, al                   ; but only if it is THIS window's, or the
    jz .take                    ; rect belongs to a layout we are not in.
    cmp bx, [fm_dvp]            ; ONE xchg is the read AND the new id's store
    jne .take                   ; (kernel size pass 18, -7): fm_btn1 draws
    call fm_btn1                ; AL up because [fm_dbtn] is the NEW id now,
.take:                          ; which differs from AL on every path that
    pop ax                      ; reaches this call - the `je .out` above
    mov [fm_dvp], bx            ; leaves only a change of window when they match
    or al, al
    jz .out
    call fm_btn1                ; ...and the one being taken, pressed
.out:
    pop bx
    pop ax
    ret
%endif

; -----------------------------------------------------------------------------
; fm_sbset - fill os88ui_ksb with THIS window's scroll bar (SPEC.md 13.10)
; in:  fm_layout has run
; out: BX = the block; every other register preserved
;
; ONE setter for all four users - the full paint, the hit test, the thumb move
; and the keyboard - so the four numbers that say where this window's bar is
; are written once and the shared element derives the rest.
; -----------------------------------------------------------------------------
fm_sbset:
    push ax
    push di                     ; the record's seven words in its own order,
    push es                     ; by stosw (kernel size pass 9): x1, y1, x2,
    push ds                     ; y2, total, fit, scroll
    pop es
    mov di, os88ui_ksb
    mov bx, [fm_rgt]            ; (BX is the output, so free until then)
    lea ax, [bx-(FM_SB_W-1)]
    stosw                       ; +0 x1
    mov ax, [fm_cy]
    add ax, FM_ROW_Y0
    stosw                       ; +2 y1
    xchg ax, bx
    stosw                       ; +4 x2 = fm_rgt
    lea ax, [bx-FM_ROW_Y0-1]    ; fm_cy - 1...
    add ax, [fm_listb]
    stosw                       ; +6 y2 = ...+ fm_listb
    mov ax, [fm_total]
    stosw                       ; +8
    mov ax, [fm_fit]
    stosw                       ; +10
    mov ax, [fm_lscr]
    stosw                       ; +12
    pop es
    pop di
    mov bx, os88ui_ksb
%ifdef OS88UI_SBDRAG
    call os88ui_sbfix           ; ...and while a thumb drag is live, word 6 is
                                ; the HAND's pos rather than the view's
                                ; (SPEC.md 13.10.5.6). One line here and no
                                ; reader downstream knows a drag exists
%endif
    pop ax
    ret

; -----------------------------------------------------------------------------
; fm_clamp_scroll - clamp fm_lscr into [0, max(total - fit, 0)], then commit
; in:  fm_total/fm_fit valid (fm_layout ran)
; out: AX = the committed scroll, [fm_lscr]; every other register preserved.
;      AX is not banked: fm_layout leaves by kretc_di straight after, and
;      fm_scroll_by reloads AX from [fm_lscr] (kernel hot-paths pass 1, size)
; Signed on purpose: click paths subtract a page first and clamp after.
;
; This is the ONE write-back of the scroll mirror into the window's own state
; block, and it is affordable to make it the only one because every scroll
; path already funnels through here - the arrows, the track pages, the four
; scan codes, and the shrink-resize self-heal above.
; -----------------------------------------------------------------------------
fm_clamp_scroll:
    push di
    mov ax, [fm_total]
    sub ax, [fm_fit]
    jns .max
    xor ax, ax
.max:
    mov di, [fm_lscr]           ; worked in DI, stored once (signed: a
    cmp di, ax                  ; scroll that went negative is pulled up)
    jle .low
    mov di, ax
.low:
    or di, di
    jns .done
    xor di, di
.done:
    mov [fm_lscr], di
    xchg ax, di
    mov di, [fm_vp]
    mov [di+FS_SCRL], ax
    pop di
    ret

; -----------------------------------------------------------------------------
; fm_paint - W_PAINT for the Disk window
; in:  SI = window ptr (content already white-filled, gfx lock held)
; out: nothing
; clobbers: nothing (flags only)
; -----------------------------------------------------------------------------
fm_paint_x:
    push bx
    mov bx, si
    call fm_draw_core
    pop bx
    ret

; -----------------------------------------------------------------------------
; fm_relayout - a SCREEN point, made content-relative, with the layout run
; in:  BX = the window, CX = absolute x, DX = absolute y
; out: CX = content-relative y, DX = content-relative x, and fm_layout's
;      mirrors published. AX clobbered
;
; Three sites made this same conversion and then called fm_layout - a click, a
; right-press and a drag drop. fm_layout preserves CX and DX, which is what
; lets the answer come back in them.
; -----------------------------------------------------------------------------
; fm_relayout_si: the same, with the `mov bx, si` its callers
; spelt at the call (kernel size pass 14: it falls into the body)
fm_relayout_si:
    mov bx, si
fm_relayout:
    push cx                     ; save the x...
    mov cx, dx                  ; ...CX = the y
    call ct_cw_wm_content           ; AX = content left, DX = content top
    sub cx, dx                  ; CX = content-relative y
    pop dx
    sub dx, ax                  ; DX = content-relative x
    jmp fm_layout               ; BX = window ptr.  Tail call, both `.cold`

; -----------------------------------------------------------------------------
; fm_onclick - W_ONCLICK for the Disk window
; in:  CX = x, DX = y (absolute), SI = window ptr (gfx lock held by caller)
; out: nothing
; clobbers: nothing (flags only)
; Test order (SPEC.md 22): buttons -> scroll bar -> rows. Buttons are
; tested only when wide enough to be drawn (the same cw guards as the
; painter - nothing invisible is ever clickable). FS_SEL holds a DIRECTORY
; index; the row math adds the scroll position and, in icon view, the column.
;
; A click anywhere cancels an in-place name (SPEC.md 22), on the reasoning
; that clicking away from a rename is how every desktop abandons one - and
; because leaving the editor armed would swallow the next keystroke too. It
; cancels one armed in ANOTHER window too: the buffer is shared, so a name
; half-typed somewhere else has nowhere left to land.
; -----------------------------------------------------------------------------
fm_onclick_x:
    call kentc_di

%ifdef OS88UI_SBDRAG
    ; A PRESS CANNOT ARRIVE DURING A LIVE DRAG, so one that does means the
    ; release never came (SPEC.md 13.10.5.7). Two ways for that: the event ring
    ; was full, and ui_arm_chk then drops a region-0 arm WITHOUT dispatching
    ; W_ONMOUSEUP; or the window went away between the two passes, which
    ; .mup_pkg tests for and skips. Either leaves the drag byte set, and a set
    ; byte is not inert - os88ui_sbfix would fix a stale pos into EVERY Disk
    ; window's bar for the rest of the session, thumb and hit test alike. This
    ; is the same shape ui_arm_chk itself is: the cheap test on the path that
    ; proves the state is stale.
    call os88ui_sbdragging
    jc .nostale
    call fm_slayout             ; preserves every register, CX/DX included
    call fm_sbset
    call os88ui_sbdrop          ; ...which takes the overlay off with it
.nostale:
%endif
    call fm_click_in            ; publish the clicked window BEFORE anything
                                ; reads or writes per-window state; bank
                                ; whether an editor line was up in THIS
                                ; window - ending one rewrites the status
                                ; line, and that is the only thing besides
                                ; the two selection bands a row click can
                                ; change (SPEC.md 22.2) - and end it:
                                ; clicking away abandons a half-typed name
                                ; (AL = [fm_wased] on the way back)
                                ; an ended editor line rewrites the status
    mov [fm_statowed], al       ; LINE and changes nothing else on this
                                ; window. It used to be ONE question with TWO
                                ; causes, the other being a retired verdict,
                                ; and verdicts are toasts now (SPEC.md 59.5).
                                ; The cheap paths below draw no text
                                ; at all, so they pay one fm_status_only for
                                ; it - where each used to escalate to a whole
                                ; repaint instead, which is what made clicking
                                ; a row a SECOND time cost a window

    mov [fm_pressx], cx         ; the ABSOLUTE point, banked before the
    mov [fm_pressy], dx         ; conversion below eats it: a drag tracks in
                                ; screen coordinates and may end in another
                                ; window entirely (SPEC.md 22.4)
    call fm_relayout_si         ; CX = content-relative y, DX = x, and the
                                ; layout mirrors published

%ifdef KERN_BIG
    ; --- the two header buttons: the press ARMS and DRAWS, nothing more ---
    ; SPEC.md 13.6/22.18. Neither has a safe prefix action - Refresh is a
    ; mount and the toggle relays the whole window - so both want the release,
    ; and a mis-aimed press can be thought better of by sliding off.
    push cx
    push dx
    mov cx, [fm_pressx]         ; ABSOLUTE: fm_bhit is shared with the two
    mov dx, [fm_pressy]         ; edges, which have nothing else to give it
    call fm_bhit                ; (keeps CX and DX)
    or al, al
    jz .sbar_abs                ; ...and the scroll bar wants the very same
                                ; four words (kernel size pass 18, -6)
    pop dx
    pop cx
    xor ah, ah
    call os88ui_arm             ; near: this file and os88ui.inc are both
    call fm_setdown             ; .cold, one segment (SPEC.md 2.6)
    jmp .quiet                  ; ...and .quiet rather than straight out,
                                ; because this press may also have retired an
                                ; editor prompt
%else
    mov al, FDH_CLICK           ; a chooser's column first (SPEC.md 38.3):
    call fdlg_hook              ; the press arms it, fdlg_onup fires it
    jc short .sbq               ; ...and .quiet, by the scroll ladder's
                                ; trampoline: .quiet is past a short jump
                                ; from here (kernel size pass 21, -3)
    cmp cx, 2                   ; BOTH buttons' rows, 2..15, asked once
    jl .sbar                    ; (kernel size pass 20)
    cmp cx, 15
    jg .sbar
    ; --- Refresh button (drawn iff cw >= 76) ---
    mov ax, [fm_cw]
    cmp ax, 76
    jl .sbar                    ; neither is drawn (the toggle wants 142)
    sub ax, 68                  ; x1 = cw-68 .. x2 = cw-6
    cmp dx, ax
    jl .viewbtn
    add ax, 62
    cmp dx, ax
    jg .sbar                    ; right of it: the toggle is LEFT of it
    call fm_reload              ; re-list where we ARE, folder included
    jmp short .btnrd            ; (under the gfx lock: stalls painters
                                ;  briefly; accepted by SPEC.md 22) - and the
                                ; toggle's near jump to .redraw, which is past
                                ; a short one (kernel size pass 21, -1)

    ; --- view toggle (drawn iff cw >= 142) ---
.viewbtn:                       ; AX = cw - 68 still
    cmp ax, 142 - 68
    jl .sbar
    sub ax, 136 - 68            ; x1 = cw-136 .. x2 = cw-74
    cmp dx, ax
    jl .sbar
    add ax, 62
    cmp dx, ax
    jg .sbar
    call fm_vflip               ; flip the view, back to the top; the
                                ; selection is kept (SPEC.md 22). The mirrors
                                ; are re-read by the repaint's own fm_layout
.btnrd:
    jmp .redraw
%endif

    ; --- scroll bar (present iff the row area is) ---
    ; SPEC.md 13.10: the shared element owns where the parts are, and this
    ; owns what they mean. A click ON the thumb pages DOWN here, which is what
    ; this window always did - the dialog does nothing there, and the element
    ; reports the thumb as a part of its own rather than choosing for them.
    ; The element takes the point ABSOLUTE and this ladder is content-
    ; relative with x in DX, so the relative pair is banked and the one
    ; banked above, at the press, is loaded: CX + [fm_cy] was DX - the
    ; content's y + the same y, which fm_layout stores out of the same
    ; wm_content (kernel size pass 18, -4). kern_big has just done exactly
    ; that for fm_bhit and arrives at .sbar_abs with it done (-6 more)
%ifndef KERN_BIG                ; (kern_small's arm FIRST: tools/stkbalance.py
.sbar:                          ; reads both arms as one text, and kern_big's
    cmp word [fm_fit], 0        ; falls into .sbar_go with the two words
    je .rows                    ; pushed that this one pushes)
    push cx
    push dx
    mov cx, [fm_pressx]
    mov dx, [fm_pressy]
%else
.sbar_abs:                      ; AL = 0, fm_bhit's miss: with no bar, the
    cmp word [fm_fit], 0        ; part ladder below reads it as "not on the
    je .sbnone                  ; bar" and goes to .rows past the same two
                                ; pops (kernel size pass 21, -4)
%endif
.sbar_go:
    call fm_sbset
    call os88ui_sbhit
%ifdef OS88UI_SBDRAG
    cmp al, OS88UI_SBTHUMB      ; SPEC.md 13.10.5: the thumb is DRAGGED here
    jne .nograb                 ; now, where it used to page down. BX is still
    mov ax, FM_SBRATE | (FM_SBRATE286 << 8)
    call os88ui_sbrate          ; the block and DX still the press, absolute;
    call os88ui_sbgrab          ; CF = 1: no thumb to take after all, so the
    mov al, OS88UI_SBTHUMB      ; ladder below pages exactly as it did
    jc .nograb
    mov al, 0xFF                ; taken: this click scrolls NOTHING yet - the
.nograb:                        ; rate decides when the view follows (13.10.5.4)
%endif
.sbnone:                        ; (kern_big's press with no row area: AL = 0)
    pop dx
    pop cx
%ifdef OS88UI_SBDRAG
    cmp al, 0xFF
    je .sbq                     ; ...and not one pixel outside the bar changed
%endif
    ; os88ui_sbhit's parts NONE..THUMB are 0..5 (apps/os88ui.inc, an SDK
    ; constant every package shares), and the five lines below are that
    ; numbering spelled as arithmetic. No %if can pin it HERE: os88ui.inc is
    ; included by fdlg.inc, after this file, and the preprocessor answers in
    ; file order.
    cbw                         ; AL = the part, 0..5, so AH = 0
    dec ax                      ; -1 none, 0 up, 1 down, 2 page up, 3 page
    js .rows                    ; down, 4 the thumb: not on the bar at all
    xchg ax, bx                 ; BL = that (BX is free: fm_sbset's block)
    mov ax, 1                   ; an arrow moves one row...
    cmp bl, OS88UI_SBPGUP - 1
    jb .sb_dir
    mov ax, [fm_fit]            ; ...the track and the thumb a page
.sb_dir:
    test bl, 5                  ; 0 (up) and 2 (page up) are the two with
    jnz .sb_move                ; neither bit: those go back. The thumb (4)
    neg ax                      ; pages DOWN, as this window always did
.sb_move:                       ; SPEC.md 22.11: the view moves, and the
    call fm_scroll_by           ; header, the buttons and the status line do
    jc .redraw                  ; not. CF = 1 is 11.3's granularity refusal
.sbq:                           ; (a free trampoline: the drag's `je` lands here)
    jmp .quiet                  ; .quiet pays the status line if this click
                                ; also retired a verdict (22.9), and nothing
                                ; else - a scroll moves no selection

    ; --- the row area ---
.rows:
    mov bx, [fm_vp]             ; BX = the state block from here on, AX the
%ifdef FM_MSEL
    cmp bx, [fdlg_blk]          ; a chooser picks ONE file: today's path
    je .rch
    call fm_hit                 ; (DI = the content x in the list: a LIST
    jc .band                    ; row is an entry only under its name,
    call fm_isicon              ; SPEC.md 22.27)
    jne .ment
    cmp di, FM_NAMEX
    jae .band                   ; (.band is past .out, out of the way of the
    jmp short .ment             ; scroll bar's `jc .redraw`)
.rch:
%endif
    call fm_hit                 ; directory index (fm_hit spares BX)
%ifdef FM_MSEL
    jc .newsel                  ; a miss is AX = 0FFFFh already: no entry
.ment:
%else
    jc .clear
%endif

                                ; a press on a row may turn into a drag
                                ; (SPEC.md 22.4), and only the pointer
    mov cx, [fm_pressx]         ; leaving the row decides which
    mov dx, [fm_pressy]
    call fm_drag                ; CF=0 = it WAS a drag, already handled. It
                                ; banks AX..DI itself (the ladder), so AX and
                                ; BX are not banked round it (kernel size
                                ; pass 17)
    jnc .redraw                 ; ...except the repaint: a drop changes this
                                ; window's own listing (a Cut left it) and
                                ; may have armed the replace question

%ifdef FM_MSEL
    ; --- a CLICK on an entry: the modifiers decide (SPEC.md 22.27) ---
    ; AX = the index, BX = DI = the block. Ctrl and Shift are read from the
    ; BIOS's shift state AFTER fm_drag has said this was not a drag - so a
    ; Ctrl+DRAG is a copy and a Ctrl+CLICK a toggle, off the same press.
    mov di, bx
    mov dx, ax                  ; DX = the index: fm_mods answers in AL
    call fm_mods
    test al, 4
    jnz .mctrl
    test al, 3
    jnz .mshift
    xchg ax, dx                 ; plain: today's click

.msingle:
    mov dx, [ui_click_t]        ; ...but a click on a SET is a new selection
    call fm_many                ; whatever row it is on: .newsel collapses
    jnz .select                 ; it, as a diff (SPEC.md 22.27)
%else
    mov dx, [ui_click_t]        ; click birth tick (EV_C), not [ticks]:
%endif
    cmp ax, [bx+FS_SEL]         ; second click on the selected entry?
    jne .select
    sub dx, [bx+FS_CLKT]        ; wrap-safe (SPEC.md 8); queued clicks
                                ; must not collapse into double-clicks.
                                ; PER WINDOW, or a click on row 3 here and
                                ; one on row 3 next door would compose
    cmp dx, FM_DBLCLK
    jae .restamp
    call fm_open_sel            ; double-click: a package or a DOCUMENT goes
    jc .redraw                  ; to somebody else's window, a folder re-lists
    jmp short .quiet            ; this one (SPEC.md 22.13.2). CF is the
                                ; ROUTINE'S answer now: the [ld_pending] test
                                ; that used to be here asked whether a PACKAGE
                                ; had been posted, and a document posts an
                                ; association instead - so every document open
                                ; took the folder's branch and repainted this
                                ; window whole for nothing.
                                ;
                                ; Through .quiet and not straight out, because
                                ; this click may also have retired an editor
                                ; prompt, which is a different question with
                                ; its own answer

.restamp:                       ; already selected, too slow to be a double
    add dx, [bx+FS_CLKT]        ; click: the entry does not move, so NOT ONE
    mov [bx+FS_CLKT], dx        ; PIXEL changes - all this click does is
    jmp short .quiet            ; re-arm the double-click window (22.2). The
                                ; `add` puts [ui_click_t] back in DX
.select:
    mov [bx+FS_CLKT], dx        ; DX = [ui_click_t], loaded above the test
%ifndef FM_MSEL                 ; (with a multi-selection it falls in, and a
    jmp short .newsel           ; miss reaches .newsel with fm_hit's 0FFFFh:
                                ; fm_mone's diff is the second click's test -
                                ; nothing differs, nothing drawn)
.clear:                         ; off the rows: the selection goes away, which
    mov ax, 0xFFFF              ; is still just a band. No FS_CLKT stamp -
                                ; empty space is not a double-clickable thing
    cmp ax, [bx+FS_SEL]         ; ...and a second click on it changes nothing
    je .quiet
%endif

.newsel:
    ; SPEC.md 22.2: two bands change and nothing else does. The old highlight
    ; is XORed off and the new one XORed on, so every row, every icon, the
    ; header, the buttons and the scroll bar stay exactly as they are - and a
    ; double-click's first half no longer flashes the whole window.
%ifdef FM_MSEL
    mov di, bx                  ; ...which is the multi-selection's own diff
    call fm_mone                ; from the selection there is - one entry or
                                ; a set (SPEC.md 22.27) - to the one entry AX,
    mov [fm_anch], ax           ; which is the Shift anchor now (0FFFFh: none,
%else                           ; so a drag select anchors where it starts)
    mov dx, [fm_lsel]           ; the mirror still names the OLD selection
    mov [bx+FS_SEL], ax
    mov [fm_lsel], ax
    xchg ax, dx
    call fm_sel_bar             ; off...
    xchg ax, dx
    call fm_sel_bar             ; ...and on
%endif
    mov al, FDH_SEL             ; a chooser reads the new selection: a Save
    call fdlg_hook              ; box takes a file's name, an Open button
                                ; its greying (SPEC.md 38.4, 38.8) - and the
                                ; bands drew no text, so a line that changed
                                ; is still owed (22.9): the same question as
                                ; .quiet's, so it falls in
.quiet:
    call fm_status_owed         ; nothing moved, so there are no bands either -
                                ; but the line may still have changed, and a
                                ; click on the row ALREADY selected owes that
    jnc .out                    ; and nothing more (CF = 1 is 11.3's
                                ; granularity refusal)

.redraw:
    call fm_repaint             ; SI still = window ptr
.out:
    jmp kretc_di
%ifdef FM_MSEL
.band:                          ; off the entries (AX = 0FFFFh), or right of
    or word [os88ui_armw], FM_BBAND ; the names in the list: a DRAG SELECT.
    jmp short .newsel           ; The press is armed as FM_BBAND - fm_ondrag
                                ; draws the run as the pointer moves, and
                                ; fm_onup's fire simply spends it - and it
                                ; selects the row it is on, or nothing: that
                                ; is the Shift anchor the run is drawn from

.mctrl:                         ; Ctrl: THIS row in or out, one band
    call fm_menter
    xchg ax, dx                 ; AX = the index
    call fm_mflip               ; (BX is spent: nothing below reads it)
    call fm_sel_bar
    mov [fm_anch], ax           ; ...and the next Shift run starts here
    call fm_mfocus              ; the focus is the row clicked
    jmp .quiet

.mshift:                        ; Shift: the run from the anchor to here
    call fm_mto
    jmp .quiet

%endif

%ifdef KERN_BIG
; -----------------------------------------------------------------------------
; fm_onup - W_ONMOUSEUP for the Disk window (SPEC.md 13.7/22.18)
; in:  CX = x, DX = y (ABSOLUTE), SI = window ptr; gfx lock held
; out: nothing (all registers preserved)
;
; The release is where a header button acts. os88ui_fire answers what the
; press armed AND spends the arm, so a release that lands anywhere else -
; another window, the desktop, off the screen entirely - still disarms; that
; is 13.7's second rule, and it is why the arm is spent before the point is
; ever looked at.
;
; The window is re-published first, because a release can arrive at a window
; that is not the last one anything painted.
; -----------------------------------------------------------------------------
fm_onup_x:
    call kentc_di               ; KENT: push ax..di





%ifdef OS88UI_SBDRAG
    call os88ui_sbdragging      ; SPEC.md 13.10.5: the release COMMITS, and it
    jc .btn                     ; commits unconditionally - a position the rate
    mov bx, si                  ; refused mid-drag is never lost, and a release
    and word [bx+W_TIMER], 0    ; that landed off the screen entirely still
                                ; ends the gesture (13.7's second rule).
                                ; 13.10.5.4.2's timer is cancelled FIRST: it
                                ; must not outlive the gesture it belongs to,
                                ; because THIS proc is its handler and a
                                ; release-then-press inside SB_IDLE would
                                ; otherwise fire a header button early. A
                                ; store of wm_timer's own sentinel, which is
                                ; all its cancel arm is
    call fm_layout
    call fm_sbset               ; ends the gesture (13.7's second rule).
    call os88ui_sbdrop          ; fm_sbset FIRST: the overlay's erase reads the
    jc .btn                     ; block's geometry. CF = 1 = the gesture was
                                ; the DIALOG's bar (13.10.5.10). FROM THE TIMER
                                ; TOO (13.10.5.4.2): the hand paused, so this
                                ; answers the pos and keeps the record
.sbscroll:                      ; (fm_ondrag_x's thumb move lands here too)
    sub ax, [fm_lscr]           ; the DIALOG's bar (13.10.5.10) - spent by the
    call fm_scroll_by           ; call above, and this release is the button
    jc .paint                   ; arm's
    jmp short .out
.btn:
%endif
    call os88ui_fire            ; AX = what the press armed, and it is CLEARED
    or ax, ax
    jz .out
    call .still                 ; is the pointer STILL on it?
    jne short fm_ondrag_x.off   ; no: thought better of. Let it up and that is
                                ; all - nothing fires: fm_ondrag_x's own tail,
                                ; the same frame (kentc_di) ending in the same
                                ; kretc_di (kernel size pass 21, -7)
.fire:
    cmp al, FM_BVIEW            ; a chooser's column (SPEC.md 38.3): let the
    jbe .hdr                    ; button up - its answer repaints nothing of
    mov ah, al                  ; its own, and a refusal must not leave it
    xor al, al                  ; drawn pressed - and hand the id over, in
    call fm_setdown             ; AH: fm_setdown keeps AX and reads AL alone
    mov al, FDH_BTN             ; (kernel size pass 18, -2)
    call fdlg_hook
    jmp short .out
.hdr:
    mov byte [fm_dbtn], 0       ; NOT fm_setdown: the repaint below draws the
                                ; whole window, this button upright with it,
                                ; and drawing it upright here first is
                                ; PERFORMANCE.md's double-draw with the
                                ; button as the flash
    cmp al, FM_BREFRESH
    jne .view
    call fm_reload              ; re-list where we ARE, folder included
    jmp short .paint            ; (under the gfx lock: stalls painters
                                ;  briefly; accepted by SPEC.md 22)
.view:
    call fm_vflip               ; flip the view, back to the top; the
                                ; selection is kept (SPEC.md 22). The mirrors
                                ; are re-read by the repaint's own fm_layout
.paint:
    jmp short fm_onclick_x.redraw ; its fm_repaint (SI still = window ptr)
.out:                           ; and kretc_di, the same frame (size pass 21)
    jmp short fm_onclick_x.out  ; a neighbour's kretc_di (size pass 21)

; .still - the question both procs ask of a press: in AX = the arm, CX/DX
; the pointer (absolute), SI the window; out BL = the armed button, AL = the
; one the pointer is over now, ZF = 1 when they are the same; fm_layout's
; mirrors current and [fm_vp] published. Clobbers AH and BX. It was written
; out in each (kernel size pass 21, -3)
.still:
    push ax
    call fm_slayout             ; ...which publishes [fm_vp] as well
    pop bx                      ; BL = the button the press armed
    call fm_bhit
    cmp al, bl
    ret

; -----------------------------------------------------------------------------
; fm_ondrag - W_ONDRAG (SPEC.md 13.8.1): the pointer moved, press still down
; in:  CX = x, DX = y (ABSOLUTE), SI = window ptr; gfx lock held
; out: nothing (all registers preserved)
;
; The same question fm_onup asks at the release, one pass early, so what is
; drawn pressed is exactly what would fire. fm_setdown draws only on a change,
; so a pointer moving INSIDE the button it pressed costs two compares and no
; pixels.
; -----------------------------------------------------------------------------
fm_ondrag_x:
    call kentc_di               ; KENT: push ax..di





%ifdef OS88UI_SBDRAG
    call os88ui_sbdragging      ; SPEC.md 13.10.5: a live thumb drag owns this
    jc .btn                     ; movement whole - a header button cannot also
    mov bx, si                  ; be armed, but asking costs one compare and
    mov ax, FM_SBIDLE           ; says so.
    call KERNEL_SEG:cw_wm_timer ; 13.10.5.4.2: EVERY movement pushes the
                                ; one-shot out, which is what makes it an IDLE
                                ; detector and not a cadence - and what it
                                ; fires is fm_onup, which reads the pause off
                                ; [ui_armw]. FM_SBIDLE = 0 needs no test of
                                ; its own - wm_timer takes 0 as CANCEL, so
                                ; that build arms nothing
    call fm_layout
    call fm_sbset               ; BX = the block; DX is still the pointer's y
    call os88ui_sbtrack         ; CF = 1: the thumb moved and the view is not
    jc .out                     ; owed a thing yet (the rate, or the same row)
    jmp fm_onup_x.sbscroll      ; ...as a DELTA, which is what fm_scroll_by
                                ; takes (SPEC.md 22.11), and a repaint on
                                ; 11.3's granularity refusal: the release's
                                ; own tail, which is this frame's (kentc_di)
                                ; ending in the same kretc_di (size pass 13)
.btn:
%endif
    call os88ui_armed           ; PEEK: the arm is the release's to spend
    or ax, ax
    jz .out
%ifdef FM_MSEL
    inc ax                      ; FM_BBAND: a DRAG SELECT (SPEC.md 22.27),
    jz .band                    ; the run from the first entry the pointer
    dec ax                      ; reached to the one it is on
%endif
    call fm_onup_x.still        ; AL = what the pointer is over now
    je .set
.off:                           ; (fm_onup_x's release off its button too)
    xor al, al                  ; off it: nothing is down
.set:
    call fm_setdown             ; ...which draws only if that CHANGED
.out:
    jmp kretc_di
%ifdef FM_MSEL
.band:                          ; off the entries, nothing changes: the run
    call fm_relayout_si         ; holds where the pointer left it
    call fm_hit
    jc .out
    mov di, [fm_vp]
    xchg ax, dx
    call fm_mto
    jmp short .out
%endif
%endif

; -----------------------------------------------------------------------------
; fm_hit - which directory entry is a content point in? (SPEC.md 22)
; in:  CX = content-relative y, DX = content-relative x; fm_layout already
;      run for the acting window
; out: CF = 0 and AX = directory index; CF = 1 = not on an entry (the header
;      band, past the last shown row, or - in icon view - right of the last
;      column), and with FM_MSEL then AX = 0FFFFh
; clobbers: AX, CX, DX, DI - and in the LIST view DI comes back as the x it
;      was handed, which fm_onclick's drag-select test reads (SPEC.md 22.27)
;
; Extracted from fm_onclick so the left-click ladder and the context menu
; (SPEC.md 12.4/22) cannot disagree about which row a point is in - the same
; "computed in one place" argument fm_layout already won for the painter and
; the hit-tester. It reads the layout mirrors, so it is only meaningful
; between an fm_layout and the next one.
; -----------------------------------------------------------------------------
fm_hit:
    mov di, dx                  ; DI = content-relative x
    mov ax, cx
    sub ax, FM_ROW_Y0           ; rebase y to row 0
    js .none                    ; the header band is not a row
    call fm_rowdiv              ; AX = visible row
    cmp ax, [fm_fit]
    jae .none                   ; below the row area
    add ax, [fm_lscr]           ; the LISTING's row, both views: in the list
    call fm_isicon              ; it IS the directory index (one `add` for
    je .chk                     ; the two arms, kernel size pass 21, -6)
    xchg ax, di                 ; icon view: column from x (AX = x, DI the
    call fm_div80               ; row, for the divide)
    xchg ax, di                 ; DI = column, AX = the row again
    cmp di, [fm_cols]
    jae .none                   ; right of the last column
    mul word [fm_cols]
    add ax, di                  ; AX = directory index
.chk:
    cmp ax, [fm_lnf]            ; past THIS window's listing: CF = 1 from
    cmc                         ; the `cmp` means INSIDE it, so flip it
%ifdef FM_MSEL
    jnc .ret
.none:                          ; ...and a miss is AX = 0FFFFh, "no entry",
    stc                         ; which the drag select and the right-click
    sbb ax, ax                  ; hand straight to fm_mone (SPEC.md 22.27)
.ret:                           ; (the `cmc`'s miss falls in: its stc is a
%else                           ; no-op there)
    ret
.none:
    stc
%endif
    ret

; -----------------------------------------------------------------------------
; fm_onkey - W_ONKEY for the Disk window
; in:  AL = ascii, AH = scan, SI = window ptr (gfx lock held by caller)
; out: nothing
; clobbers: nothing (flags only)
; While this window's FS_EDIT is set the handler SWALLOWS EVERY KEY and none
; of the shortcuts below apply (SPEC.md 22). That is binding, not defensive:
; with the bare-letter shortcuts live, typing a folder named 'BAK' would
; switch to drive B: on its very first character and the name would be
; half-eaten.
;
; Otherwise: 'a'/'A' mounts drive 0, 'b'/'B' drive 1, 'r'/'R' remounts THIS
; window's drive (disk_mount under the gfx lock stalls painters briefly;
; accepted by SPEC.md 22). 'v'/'V' toggles the view. Up/Down/PgUp/PgDn (scan
; 48h/50h/49h/51h) scroll the view. Enter opens the selection like a
; double-click. DELETE arms File > Delete's confirmation on the selection -
; the one destructive command with a key, and it is one because the key
; carries no ASCII (so no typed character can reach it), because it only ARMS
; a line that a SECOND press of the same key has to answer, and because that
; body is FMC_DELETE itself rather than a second copy of it. Only the front
; window is sent keys at all (SPEC.md 13), so there is no focus concept to
; get wrong.
; -----------------------------------------------------------------------------
%ifdef KERN_BIG
; -----------------------------------------------------------------------------
; fm_onwheel_x - W_ONWH for the Disk window (SPEC.md 13.18.3)
; in:  AX = signed notches, positive toward the user; SI = window, lock held
;
; THE VIEW MOVES AND THE SELECTION DOES NOT - the arrow keys' .selmove is the
; one thing skipped - so this is .scr_move entered with its own count. THREE
; ROWS A NOTCH IN THE LIST and ONE in the icon grid, where a row is an icon
; cell about three list rows tall. A window being NAMED swallows it, as it
; swallows every key: the editor's box is drawn at its row.
; -----------------------------------------------------------------------------
fm_onwheel_x:
    call kentc_di
    call fm_svp_set             ; DI = this window's state, as fm_onkey_x has
    test byte [di+FS_EDIT], ~FM_ESAVE & 0xFF ; 0 (none) and 8 (the Save
    jnz fm_onkey_x.outI         ; box, on the status line) scroll; 1-7 do
                                ; not, and leave by the key handler's own
                                ; `jmp kretc_di`, just below (-3)
    call fm_slayout             ; fm_scroll_by clamps against the live layout
    call fm_isicon
    jne .grid
    mov dx, ax                  ; (DX is banked)
    shl ax, 1
    add ax, dx
.grid:
    jmp fm_onkey_x.scr_move
%endif

fm_onkey_x:
    call kentc_di

    call fm_svp_set             ; publish the window this key belongs to

    mov dx, ax                  ; a Standard File chooser's keys first:
    mov al, FDH_KEY             ; Escape cancels it (SPEC.md 38.1).
    call fdlg_hook              ; DX is scratch here and
    mov ax, dx                  ; banked by the entry
    jc .outI                    ; (the editor's exit, below: a short jump)
    cmp byte [di+FS_EDIT], 0
    je .noedit                  ; NAMING: nothing below is reachable - and the
                                ; prompt already owns the line, so there is no
                                ; verdict on it to retire. The editor's keys
                                ; are HERE, IN LINE and before the command
                                ; keys, with their own exit (kernel size pass
                                ; 11): a routine this long put the ladder's
                                ; bodies and its two hubs out of a short
                                ; jump's reach from each other, and NASM made
                                ; eleven of its jumps five bytes
.editing:
    cmp byte [di+FS_EDIT], FM_ESAVE
    jne .notbox                 ; a Save chooser's box takes the characters
    or al, al                   ; and leaves the arrows to the selection - or,
    jz .keys                    ; on kern_small, to the scroll (SPEC.md 38.4)
.notbox:
    or al, al
    jnz .edkey                  ; a bare scan code is swallowed and nothing
    cmp ax, 0x5300              ; moves - with ONE exception, because the key
    jne .outI                  ; that says yes to the delete confirmation
    cmp byte [di+FS_EDIT], 3    ; carries no ASCII. The MODE is tested HERE so
    jne .outI                  ; that every other mode's swallow stays byte
    call fm_delrep              ; for byte what it was: mode 4 in particular
    jc .outI                   ; reads "any other key" as STOP the paste, and
                                ; a scan code must not be able to answer that.
                                ; CF = 1 is typematic - a repeat is not a
                                ; press (SPEC.md 22/9.6.1), and it is
                                ; SWALLOWED rather than read as "no", so the
                                ; confirmation is still up for the deliberate
                                ; second press
.edkey:
    call fm_editkey
    sbb bx, bx                  ; BANK THE ANSWER (0 / -1) BEFORE THE COMPARE
                                ; BELOW WRITES CF (SPEC.md 22.13.3).
                                ; `cmp word [x], 0` cannot borrow, so it
                                ; CLEARED the carry every time and the `jc`
                                ; under it was dead code: a Delete, a Rename
                                ; or a New Folder committed and then took the
                                ; status line's cheap path, leaving the row it
                                ; had just removed on the glass. BX is free
                                ; here - fm_onkey_x pushed it and nothing
                                ; below this label reads it
    mov ax, [fdlg_win]          ; (the chooser ITSELF draws as any Disk
    or ax, ax                   ; window does: it is the one on top). AX is
    jz .nomodal                 ; free: the key was banked, and nothing below
    cmp ax, si                  ; reads it
    jne .outI                   ; **THIS KEYSTROKE PUT A MODAL DIALOG UP**
                                ; (SPEC.md 18.99.8/38.2), so everything it
                                ; changed about this window is behind one now
                                ; and drawing it would draw OVER the dialog -
                                ; measured, as a Disk window repainted whole
                                ; on top of a Save box it had just opened. A
                                ; self-initiated repaint clips to the window
                                ; and not to what is above it, which is right
                                ; everywhere else because a window that has
                                ; the keyboard is the window on top. The
                                ; modal dialog is the one exception and this
                                ; is the general test for it - no flag, and
                                ; it cannot fire wrongly: a dialog that was
                                ; already up would have taken this key
                                ; (fdlg_top)
.nomodal:
    or bx, bx
    jnz .rdI                    ; it changed the listing or the mode
    call fm_status_only         ; ...otherwise the name being typed lives on
    jnc .outI                   ; the status line and that is ALL that moved.
.rdI:                           ; CF = 1 is 11.3's granularity refusal. The
    call fm_repaint             ; editor's own copy of .redraw/.out: three
.outI:                          ; bytes, where reaching the routine's would
    jmp kretc_di                ; cost nine of relaxed jumps

.noedit:
    mov byte [fm_statowed], 0   ; no editor line was up, so this keystroke
                                ; owes the status line nothing. It used to owe
                                ; one whenever it retired a verdict, and the
                                ; debt had to be RECORDED because the scroll
                                ; keys stopped drawing the line (22.11).
                                ; Verdicts are toasts now (SPEC.md 59.5)

    cmp al, 13
    je .enter
    cmp al, 8                   ; Backspace goes up, the way it does in every
    je .updir                   ; file manager since (SPEC.md 22)
    cmp al, 0x18                ; Ctrl+X / Ctrl+C / Ctrl+V (SPEC.md 22.3).
    je .cut                     ; CONTROL codes, not bare letters: 'c' and
    cmp al, 0x03                ; 'v' are already this window's own shortcuts
    je .copy                    ; and int 16h hands these straight over
    cmp al, 0x16
    je .paste
%ifdef FM_MSEL
    cmp al, 0x01                ; Ctrl+A: select every entry (SPEC.md 22.27)
    je .selall
%endif
    and al, 0xDF                ; ONE case fold for the letters below, AFTER
                                ; the control codes (a fold would turn '-'
                                ; into 13). Only 'x'/'X' reach 'X'; AL = 0
                                ; (a bare scan code) stays 0 for the Delete
                                ; word test; AH is untouched for the scroll
                                ; keys; AL is pushed at entry
    mov bx, fm_keytab           ; V N A B R: one TABLE, five bodies that
.kscan:                         ; each ARE a menu command's (fm_keytab) and
    cmp al, [bx]                ; all end in the full repaint
    je .khit
    add bx, 3
    cmp bx, fm_keytab_end
    jb .kscan
    cmp ax, 0x5300              ; Delete, tested as the WHOLE word: AH is the
    je .delete                  ; scan and AL must be 0, because with NumLock
                                ; ON this very key is '.' and a typed dot must
                                ; never arm a delete (the SPEC.md 38 name box
                                ; makes the same test for the same reason)
    ; THE FOUR SCROLL KEYS ARE ONE EXPRESSION. Up is 0x48, PgUp 0x49, Down
    ; 0x50, PgDn 0x51 - subtract 0x48 and the residues are 0, 1, 8 and 9, so
    ; bit 0 says "a PAGE" and bit 3 says "DOWNWARD", and every other scan code
    ; leaves a bit outside {1,8} set (checked over all 256). DL is free here:
    ; fm_onkey_x pushes DX, and fm_layout preserves DX and AX. BX is the
    ; table walk's spent pointer, which nothing below reads
.keys:
    mov dl, ah
    sub dl, 0x48
    test dl, 0xF6
    jnz .out                    ; (a short jump since kernel size pass 11)
    call fm_slayout             ; the scroll keys clamp against the live
                                ; layout (fm_fit/fm_total); fm_scroll_by
%ifdef KERN_BIG
    mov ax, [fm_lsel]           ; WITH A SELECTION THE KEYS MOVE IT, and the
    cmp ax, [fm_lnf]            ; view follows (SPEC.md 22.26); with none
    jb .selmove                 ; they scroll, as they always did
%endif
    mov ax, 1                   ; commits the mirror and draws what moved
    test dl, 1                  ; ...a page, or one row
    jz .scr_one
    mov ax, [fm_fit]
.scr_one:
    test dl, 8                  ; ...downward, or up
    jnz .scr_move
    neg ax
                                ; ...and on into .scr_move: the move
.scr_move:                      ; SPEC.md 22.11, the fm_onclick .sb_move path
    call fm_scroll_by
    jc .redraw
    jmp short .owed             ; the keystroke may also have retired a
                                ; verdict (22.9), which nothing above draws
                                ; now that the header band is left alone

.updir:
    mov bx, fm_keyup - 1        ; Backspace: the table's sixth body, which
.khit:                          ; no letter reaches (it is tested BEFORE the
    push si                     ; fold). The bodies clobber SI - fm_c_up
    call [bx+1]                 ; does - which .redraw still needs as the
    pop si                      ; window pointer
    jmp .redraw

.enter:
    call fm_sel_ok              ; 0xFFFF (none) also fails this
    jnc .out
    call fm_open_sel            ; same as a double-click - INCLUDING the
    jc .redraw                  ; answer (SPEC.md 22.13.2). This site had no
    jmp short .owed             ; (the scroll's .scr_move is above, so Enter
                                ; no longer falls into it)

.delete:
    call fm_delrep              ; stamp it, so the CONFIRMING press can tell
    mov bl, FMC_DELETE          ; itself from this one's typematic repeat -
    SKIPF2                      ; CF is ignored here, because arming twice is
                                ; the same line asked for twice and the
                                ; keystroke is only destructive at the answer.
                                ; It skips .cut's load as the three keys skip
                                ; each other's (kernel size pass 20, -2)
.cut:                           ; THE THREE CLIPBOARD KEYS load BL and skip
    mov bl, FMC_CUT             ; each other's load, and BH is cleared once
    SKIPF2                      ; (kernel size pass 17: they were three
.copy:                          ; `mov bx` and two `jmp short`)
    mov bl, FMC_COPY
    SKIPF2
.paste:
    mov bl, FMC_PASTE
    mov bh, 0
.cmd:
    mov [fm_cmdwin], si         ; fm_docmd repaints and clobbers everything -
    call fm_docmd               ; and .out is the ladder, which puts SI back,
    jmp .out                    ; so it is not banked here (kernel size pass
                                ; 17). fm_docmd has already repainted

%ifdef FM_MSEL
.selall:                        ; Ctrl+A (beside the ladder's other bodies, so
    call fm_slayout             ; that its `je` stays short)
    cmp di, [fdlg_blk]          ; a chooser picks one file
    je .out
    call fm_menter
    mov ax, 0FFFFh              ; the run 0..all, the focus on the first
    xor dx, dx
    call fm_mto.run
    jmp short .out
%endif

.owed:
    call fm_status_owed         ; test at all and fell straight into the
                                ; repaint, so Enter redrew the whole window
                                ; for a PACKAGE too, where the double-click
.owedcf:                        ; (an arrow's Save-box line joins here)
    jnc .out                    ; beside it had known better since 22.17.
                                ; The keystroke may still have retired a
                                ; verdict (22.9), which is the .scr_move
                                ; ladder above and the same answer

.redraw:
    call fm_repaint             ; SI still = window ptr

.out:
    jmp kretc_di

%ifdef KERN_BIG
    ; --- the arrows and PgUp/PgDn MOVE A SELECTION (SPEC.md 22.26) -------
    ; AX = the selection, DL = the scroll keys' bits (1 a page, 8 downward),
    ; DI = the block, SI = the window, the layout current. A ROW is one entry
    ; in the list and a grid row of fm_cols in the icon view, so Up and Down
    ; mean the same thing on the screen in both.
.selmove:                       ; (CX is scratch: kentc_di banked it)
    mov bl, dl
    mov cx, [fm_cols]           ; 1 in the list: fm_slayout stored it so

    push ax                     ; the old selection
    mov ax, cx
    test bl, 1
    jz .sone
    mul word [fm_fit]           ; ...or a page of rows
.sone:
    test bl, 8
    jnz .sdown
    neg ax
.sdown:
    pop dx
    add ax, dx
    jns .slo
    xor ax, ax
.slo:
    cmp ax, [fm_lnf]
    jb .sin
    mov ax, [fm_lnf]
    dec ax
.sin:
    cmp ax, dx
    je .out                     ; at an end: nothing moves, nothing drawn
%ifdef FM_MSEL
    push ax                     ; SHIFT: the focus moves and the selection
    call fm_mods                ; becomes the run from the anchor to it -
    test al, 3                  ; away from the anchor selects, back towards
    pop ax                      ; it unselects (SPEC.md 22.27)
    jnz .sshift
    mov dx, ax                  ; plain: the band moves as the diff of the
                                ; selection there is - one entry or a set -
    call fm_mone                ; to the new one, BEFORE the view follows:
%else                           ; fm_lsel_bar lifts and relays it whole
    xchg ax, dx
    call fm_sel_bar             ; the old band off (22.2) - and nothing for
    or word [fm_lsel], -1       ; a scroll below to carry: fm_scrollpaint
    mov [di+FS_SEL], dx         ; lifts and relays [fm_lsel]
%endif
    mov ax, [ui_click_t]        ; ...and the double-click window shut: the
    sub ax, FM_DBLCLK           ; last click's stamp is the OLD row's, and
    mov [di+FS_CLKT], ax        ; one click on the new one is not a second
    mov al, FDH_SEL             ; a chooser's answer to a new selection:
    call fdlg_hook              ; a Save box takes a file's name, an Open
    mov ax, dx                  ; button its greying (SPEC.md 38.4)
%ifdef FM_MSEL
.sfol0:                         ; (the Shift path joins here, AX = the focus)
%endif
    xor dx, dx
    div cx                      ; AX = its row
    sub ax, [fm_lscr]
    jl .sfol                    ; above the view: up by that many
    inc ax
    sub ax, [fm_fit]
    jle .sbar                   ; in the view: nothing scrolls. Below it:
.sfol:                          ; down until it is the last. Either way here
                                ; AX is NOT 0 (a `jl` or a `jg` brought it),
                                ; and .sbar reads neither AX nor a flag: the
                                ; `xor ax, ax` and the `or ax, ax / jz` that
                                ; asked again went (kernel size pass 23, -6)
    call fm_scroll_by           ; the blit tier where it can (22.11)
    jc .redraw                  ; a clip region: the whole window
.sbar:
%ifndef FM_MSEL                 ; (drawn already, and the scroll carried it)
    mov ax, [di+FS_SEL]
    mov [fm_lsel], ax
    call fm_sel_bar             ; ...and the new band on
%endif
    cmp byte [di+FS_EDIT], FM_ESAVE
    jne .out                    ; a Save box that took a name redraws its
    call fm_status_only         ; line, nothing else - and .owed's own tail
    jmp .owedcf                 ; reads its CF (near on MSELOFF=1)

%ifdef FM_MSEL
.sshift:                        ; AX = the new focus: the run is drawn
    xchg ax, dx                 ; FIRST, as a diff, and the view follows
    call fm_mto                 ; with it (AX = the focus)
    jmp short .sfol0

%endif
%endif

; -----------------------------------------------------------------------------
; fm_delrep - is this Delete keystroke a typematic REPEAT? (SPEC.md 22)
; in:  nothing
; out: CF = 1 if it arrived less than KBM_GAP ticks after the last one.
;      All registers preserved.
;
; Delete ARMS the confirmation and Delete ANSWERS it, so a key held down would
; otherwise put the line up and then say yes to it on its own repeat ~9 ticks
; later - a file deleted by one keystroke, in the one mode written to make
; that impossible.
;
; KBM_GAP is SPEC.md 9.6.1's constant and is used rather than copied: typematic
; arriving ~1.8 ticks apart and a deliberate press 4+ is a fact about the
; KEYBOARD, not about the keyboard mouse, and two numbers for it could drift.
;
; The stamp moves on an IGNORED repeat too, or a held key drifts past the gap
; and fires anyway - [kbm_btick]'s own lesson. Its power-on value cannot
; matter: the ARM stamps it, and nothing can be confirmed before it is armed.
;
; [ticks] is read ONCE, and the stamp then gains (now - then), which leaves it
; holding that same `now` with no second register to bank (kernel size pass
; 21, -5).
; -----------------------------------------------------------------------------
fm_delrep:
    push ax
    mov ax, [ticks]
    sub ax, [fm_delt]           ; wrap-safe, like every other tick compare in
    add [fm_delt], ax           ; this tree (the sign of a difference, never
    cmp ax, KBM_GAP             ; two absolute readings compared); the stamp
    pop ax                      ; is now. `pop` does not touch flags, so the
    ret                         ; compare's CF is the answer

; =============================================================================
; Navigation and the shared open path (SPEC.md 19.2/22)
; =============================================================================

; -----------------------------------------------------------------------------
; fm_open_sel - open one directory entry: THE open path (SPEC.md 22)
; in:  AX = index into THIS window's listing, already checked against FS_N;
;      gfx lock held, [fm_vp] published
; out: CF = 1 THIS WINDOW'S LISTING CHANGED and the caller owes it a full
;      repaint; CF = 0 nothing in this window moved at all. All registers
;      preserved.
;
; Shared by the double-click, by Enter and by File > Open, so those three can
; never drift apart. The SPEC.md 19 type word decides: 2 is a folder and
; re-lists this window; anything else goes to the loader, which rejects a
; type-0 file as "Bad package" - the truthful verdict for double-clicking a
; data file.
;
; THE ANSWER IS THIS ROUTINE'S BECAUSE THE BRANCH IS (SPEC.md 22.13.2). All
; three callers used to ask `[ld_pending] != 0` instead - "did this post a
; PACKAGE load?" - which is a PROXY for "did this navigate", and the two
; parted the day a third outcome arrived. A document (SPEC.md 54.4) posts an
; ASSOCIATION and no package index, so it answered the folder's answer and
; every document open repainted the Disk window whole: a white fill and some
; forty font_strs, immediately before the program it launched was drawn over
; the top of them. That is fm_docmd's own argument about Timer and Bounce,
; one branch away from where it was made - and ui.inc's `.chk_ld` carries the
; identical warning about the identical word, one level up.
;
; Before this branch existed a folder double-click reached ld_run_body, which
; rejects type != 1, and the window reported "Bad package" for an operation
; that had nothing to do with packages.
;
; The loader gets the poster's state block in [ld_pwin] as well as the index,
; and that pairing is binding: the index means nothing except inside this
; window's listing, and a background window's listing is a real listing it is
; entitled to act on. Without it a click here would load whichever file sits
; at that index in whatever happens to be mounted - and it would pass every
; SPEC.md 21 validation on the way.
;
; Both the cluster and the name are taken out of the staged entry BEFORE
; anything acts: fm_go remounts, and a mount rebuilds dsk_ent - the very
; buffer fmv_get_dir just handed back a pointer into.
; -----------------------------------------------------------------------------
fm_open_sel:
    call kentc_di
    mov di, [fm_vp]
    call fmv_gdtype             ; SI -> the staged 32-byte entry, and its
    mov bx, [si+18]             ; type against 2 (a `mov` writes no flag).
    LST_HI si                   ; ...and its high word (19.12.6)
                                ; Its first cluster, banked before the mount
                                ; (kernel size pass 18: the compare is
                                ; fmv_gdtype's own, -4).
                                ; 2 = a folder, 3 = the parent link (19.5):
    jae .folder                 ; both of them navigate, neither is loadable
    push ax                     ; a FILE in the Standard File chooser is its
    mov al, FDH_PICK            ; answer, or its Save box's name - never a
    call fdlg_hook              ; launch (SPEC.md 38.4)
    pop ax
    jc .quiet
%ifdef OS88_ASSOC
    cmp word [si+16], 0         ; a DATA file with an association opens in
    jne .package                ; its program instead of reaching the loader
%ifdef OS88_IMG
    ; ...and a *.IMG is MOUNTED as a drive, or unmounted if it is one
    ; (SPEC.md 18.101). The NAME is the only resident test: the size, the
    ; host, the chain and whether it is already a drive are all DISKOPS.DRV's,
    ; and so is every verdict but the one it cannot say - that it could not be
    ; read. The name test is dsk_is_img, which the listing's icon pass
    ; (SPEC.md 18.101.6) asks the same question with.
    call dsk_is_img
    jne .noimg                  ; AX, the index, untouched on this path
    mov dl, CLV_MOUNT
    call fm_imgcall             ; BP is kept by the verb: kretc_di below
    jmp short .quiet            ; restores AX..DI and not BP
.noimg:
%endif
    call assoc_post_x ; (SPEC.md 54.4); without one it still goes
    jnc .quiet                  ; there and still says "Bad package", which
%endif                          ; is the truthful verdict it always was -
                                ; which is exactly what kern_small answers for
                                ; EVERY data file (SPEC.md 54.0), by falling
                                ; through to the package route the same way
.package:
    inc ax                      ; index + 1: ui.inc runs the loader once the
%ifdef DSK_BIGDIR               ; lock drops (SPEC.md 21) - a WORD on this
    mov [ld_pending], ax        ; build (SPEC.md 22.6.4: index 255 + 1 is
    inc byte [ui_post]          ; 256, whose low byte is the 0 that means
                                ; "none"), and SAY SO with the shared idiom
                                ; rather than AL, which is 0 there too
%else
    mov [ld_pending], al        ; a BYTE, and AH is 0 anyway: the index came
                                ; out of a [dsk_nmax]-bounded loop
    mov [ui_post], al           ; ...and SAY SO once (SPEC.md 13.13): AL is
                                ; the index + 1, so never 0
%endif
    mov [ld_pwin], di           ; ...resolved against THIS window (22.1)
.quiet:
    clc                         ; A PACKAGE AND A DOCUMENT BOTH OPEN SOMEBODY
    jmp short .out              ; ELSE'S WINDOW. Not one pixel of this one
                                ; changed: no listing, no selection (the first
                                ; click of the double-click made it, and it is
                                ; already on the glass), and no status line -
                                ; SPEC.md 59.5 took the verdicts out to the
                                ; toast, so 'Bad package' is a menu-bar strip
                                ; now and not a line of this window
.folder:
    call fm_stage_name          ; fm_name = the folder's display name, out
    mov ax, bx                  ; of the staged entry while it still exists
    mov si, fm_name
    cmp word [fm_ftype], 3      ; ...except '..', which is the way UP and so
%ifdef KERN_BIG                 ; is named by the path and not by the row
    lea bx, [di+FS_PATH]        ; SI -> fm_name, which pth_push preserves; BX
                                ; is free, its cluster already banked in AX.
    je .up                      ; (lea moves no flag: the cmp still decides)
    call pth_push
    jmp short .titled
.up:
    call pth_pop                ; SI = the folder we arrive in, or 0
%else                           ; kern_small keeps no path, so the parent
    jne .titled                 ; cannot be named (SPEC.md 22) - and these two
    xor si, si                  ; instructions are the SHAPE this site shipped
%endif                          ; with, so its bytes do not move
.titled:
    call fm_go                  ; ...and THIS one really did replace the
    stc                         ; listing, the selection and the caption
.out:
    jmp short fm_go.tail                ; (`pop` and `ret` leave the flags alone, so the answer survives the epilogue)


; -----------------------------------------------------------------------------
; fm_go - move THIS window to a directory (SPEC.md 19.2/22)
; in:  AX = the directory's first cluster (0 = the root), SI = a NUL display
;      name to title the window with, or 0 = derive it; gfx lock held,
;      [fm_vp] published
; out: nothing (all registers preserved)
;
; Navigation is per window and nothing else moves: the drive comes out of the
; block, and fmv_load re-lists the volume, refills THIS window's cache and
; resets its selection, scroll and error line. Another window sitting in the
; folder we just left keeps painting its own cache, untouched.
; -----------------------------------------------------------------------------
fm_go:
    call kentc_di
    mov dx, ax
    call fm_vpdrv
    call fmv_load
    call fm_settitle            ; SI is still the caller's name (or 0)
.tail:                          ; ...and fm_reload's tail too
    jmp kretc_di

; -----------------------------------------------------------------------------
; fm_mount - point THIS window at a drive's root, from scratch (SPEC.md 22)
; in:  DL = drive (0 = A:, 1 = B:); gfx lock held, [fm_vp] published
; out: nothing (all registers preserved)
;
; The body behind the a/b keys and the Folder menu's Drive A: / Drive B: -
; one copy, so a drive CHANGE can never mean two slightly different things.
; Unlike fm_go this is not navigation: it lands at the ROOT deliberately,
; because a disk you just put in the other drive has no meaningful "current
; folder".
;
; The Folder menu's two commands are its first lines (fm_cmd_tab): Drive B:
; falls straight in, and Drive A: is two bytes of short jump - where each used
; to be a stub in the command block that jumped here (size pass 5).
; -----------------------------------------------------------------------------
fm_c_drva:                      ; Nav > Drive A:
    xor dl, dl
    SKIPF2                      ; (test ax, imm16 over the mov dl: DL kept, no
fm_c_drvb:                      ; flag read before fm_mount sets one - pass 15)                      ; Nav > Drive B:
    mov dl, 1
fm_mount:
    call kentc_di
    mov al, dl
    xor dx, dx                  ; the root
%ifdef OS88_FAT32
    mov [dsk_ch], dx            ; ...and its high word (SPEC.md 19.12.3)
%endif
    mov di, [fm_vp]
    call fmv_load
    call fm_settitle0           ; ...which titles itself
    jmp short fm_go.tail        ; a neighbour's kretc_di (size pass 21)

; -----------------------------------------------------------------------------
; fm_reload - re-list this window WHERE IT IS (SPEC.md 22)
; in:  gfx lock held, [fm_vp] published
; out: nothing (all registers preserved)
;
; The body behind the Refresh button, the r key and Nav > Refresh. It used
; to be fm_mount, which meant every refresh silently walked the user back to
; the root - the one thing a refresh must not do, since the reason to press
; it is that the folder you are LOOKING at may have changed. The cwd is
; re-entered through the same validated pipeline a navigation uses, so a disk
; swapped underneath it fails the mount and lands at the root with the write
; gate shut (SPEC.md 19.2) - bounded, and the same answer a bad disk has
; always given.
;
; The title is left alone on purpose. fm_settitle takes the folder's NAME
; from the caller, and a refresh has no caller who knows it: re-deriving it
; would need the parent's listing, i.e. a second whole mount to print a
; string. The caption is already right, because nothing moved.
; -----------------------------------------------------------------------------
fm_reload:
    call kentc_di
    call fmv_hload_vp
    jmp short fm_go.tail

%ifdef KERN_BIG
; =============================================================================
; The remembered path (docs/plans/completed/TITLE-PLAN.md) - KERN_BIG only
;
; Four routines over the PTH_* block above. They are SHARED with fdlg.inc,
; which keeps one for the modal dialog, so they carry a prefix of their own
; rather than fm_ - both modules are .cold, so the call is near and the
; segment is COLD_SEG for caller and callee alike (SPEC.md 2.6).
;
; Every one of them takes BX -> the block and touches the volume not at all.
; That is the whole design: there is no FAT path and no redirector path here
; to keep in step, because the only thing the two volume kinds disagree about
; is identifiers and none of these reads one.
; =============================================================================

; -----------------------------------------------------------------------------
; pth_clear - this window is at a root, or somewhere it cannot name
; in:  BX -> the path block
; out: nothing (all registers and flags preserved)
; -----------------------------------------------------------------------------
; fm_pthseed - start block DI's path where it was PUT (SPEC.md 22): empty,
; then SI's name when there is one and the folder is not a root - a FRAGMENT,
; so nothing above the seed is recorded and going up reads 'Folder'. fm_kinit
; and fm_choose's in-place move. BX is PRESERVED: the second caller's BX is
; the window it repaints next, and an unbanked `lea` here handed that repaint
; the path buffer instead. Flags clobbered.
fm_pthseed:
    push bx
    lea bx, [di+FS_PATH]
    call pth_clear
    FS_CWD_TST di
    je .out                     ; a root has no path, whatever it was asked for
    or si, si
    jz .out
    call pth_push
.out:
    pop bx
    ret

%if PTH_LOST != 0 || PTH_BUF != 1
  %error "pth_clear empties PTH_LOST and the buffer's first byte with ONE word store"
%endif
pth_clear:                      ; clobbers flags: `and` for the `mov` (kernel
    and word [bx+PTH_LOST], 0   ; size pass 18, -1; both callers' next flag
    ret                         ; read is a compare). Nothing lost, and an
                                ; empty buffer

; -----------------------------------------------------------------------------
; pth_lastsep - the last separator in the path (module-internal)
; in:  BX -> the path block
; out: AX = its address, or BX = the path has none (one component, or empty):
;      the byte BEFORE the buffer, so that AX+1 is where the last component
;      starts either way (PTH_BUF is 1)
; clobbers: AX (the output), flags
;
; Bounded by PTH_MAX rather than by the NUL it is looking for. The buffer is
; terminated by construction - pth_clear writes one and pth_push writes one -
; and a scan that trusts that would walk into the next window's block if it
; were ever untrue.
; -----------------------------------------------------------------------------
%if PTH_BUF != 1
  %error "pth_lastsep's no-separator answer is BX, one byte before the buffer"
%endif
pth_lastsep:
    push cx
    push di
    mov ax, bx
    lea di, [bx+PTH_BUF]
    mov cx, PTH_MAX
.s:
    cmp byte [di], 0
    je .done
    cmp byte [di], '\'
    jne .n
    mov ax, di
.n:
    inc di
    loop .s
.done:
    pop di
    pop cx
    ret

; -----------------------------------------------------------------------------
; pth_pop - the user has gone up one level
; in:  BX -> the path block
; out: SI -> the folder they arrive in, or 0 = it cannot be named
; clobbers: SI (the output), flags
;
; Both arms END IN pth_leaf, which it falls into: a level the buffer never
; held is one fewer, and if that was the LAST of them we are back AT the
; buffer's own end, which IS named - pth_leaf answers 0 for every other
; count, so the test is its and not this (answering 0 at zero would throw
; away a name the buffer is holding, the one way this can be wrong in the
; direction of saying LESS than it knows). A real level cuts the buffer at
; its last separator - the parent is the prefix that is left - or, with
; none, at its start: one component, so above it is the root, which names
; itself out of FS_CWD and never out of this buffer (pth_leaf's empty arm;
; docs/plans/completed/TITLE-PLAN.md 4.2).
; -----------------------------------------------------------------------------
pth_pop:
    cmp byte [bx+PTH_LOST], 0
    jne .lost
    push ax
    call pth_lastsep            ; AX = the cut, or BX with no separator...
    mov si, ax
    cmp ax, bx
    jne .cut
    inc si                      ; ...which cuts at the buffer's first byte
.cut:
    mov byte [si], 0
    jmp short pth_leaf.held     ; AX still banked: pth_leaf's own pop takes it
.lost:                          ; (kernel size pass 18, -1)
    dec byte [bx+PTH_LOST]      ; one of the levels the buffer never held

; -----------------------------------------------------------------------------
; pth_leaf - the name of the folder this path ends at
; in:  BX -> the path block
; out: SI -> a NUL-terminated name, or 0 = it cannot be named
; clobbers: SI (the output), flags
; -----------------------------------------------------------------------------
pth_leaf:
    push ax
.held:
    cmp byte [bx+PTH_LOST], 0
    jne .none                   ; below what the buffer records
    cmp byte [bx+PTH_BUF], 0
    je .none                    ; empty: a root, and a root names itself
    call pth_lastsep
    mov si, ax
    inc si                      ; the byte after the last separator - or,
    SKIPAX2                     ; over the xor, AX being popped (pass 16)
.none:
    xor si, si
.out:
    pop ax
    ret

; -----------------------------------------------------------------------------
; pth_push - the user has descended into a folder
; in:  BX -> the path block, SI -> its NUL-terminated display name
; out: nothing (all registers preserved)
;
; It writes TENTATIVELY and takes the write back, and that is not tidiness: a
; push that ran out of room half way would leave a partial component in the
; buffer, and every later pop would then hand a window a name that is not any
; folder's. So every byte - the separator, the name, its NUL - is written only
; while CX says there is room for it, and running out puts the NUL back where
; the path ended: the PATH is left exactly as it was (what lies past its NUL
; is nobody's) and PTH_LOST counts the level, which is recoverable - the name
; comes back when the user climbs out again. It was a measuring pass and then
; a copy, the same arithmetic twice (size pass 10): a push fits exactly when
; separator + name + NUL <= CX, which is the copy's own bound. A 16-byte name
; field is NUL-PADDED rather than terminated, and CX (<= PTH_MAX) is what
; bounds the read, as the measuring pass's own PTH_MAX cap did.
; -----------------------------------------------------------------------------
pth_push:
    call kentc_di
    cmp byte [bx+PTH_LOST], 0
    jne .lose                   ; already below the buffer: stay there, and
                                ; count this level so the way back up is right
    lea di, [bx+PTH_BUF]        ; DI -> the NUL, CX = bytes from it to the end
    mov cx, PTH_MAX
.scan:
    cmp byte [di], 0
    je .atend
    inc di
    loop .scan
    jmp short .lose             ; no terminator: cannot happen, and refusing
                                ; beats writing past the block to prove it
.atend:
    mov dx, di                  ; where the path ends, for the take-back
    cmp byte [bx+PTH_BUF], 0    ; DI is at the buffer's start exactly when
    mov al, '\'                 ; the path is EMPTY - and a separator goes
    jne .put                    ; first unless it is (`mov` writes no flag)
.copy:
    lodsb                       ; DF=0 per SPEC.md 1
.put:
    jcxz .undo                  ; no room for this byte: it does not fit
    mov [di], al
    inc di
    dec cx
    or al, al
    jnz .copy
    jmp short .out              ; the NUL went in: it fitted
.undo:
    mov di, dx
    mov byte [di], 0            ; the path as it was
.lose:
    inc byte [bx+PTH_LOST]
.out:
    jmp short fm_oncmd_x.out    ; a neighbour's kretc_di (size pass 21)

%endif                          ; KERN_BIG

; -----------------------------------------------------------------------------
; fm_settitle - point the window's caption at where the volume now is
; in:  SI = a NUL display name, or 0
; out: nothing (all registers preserved)
;
; The window's own FS_CWD is the authority, not SI. A failed mount leaves it
; at the root (SPEC.md 19.2), and titling the window with the folder we
; failed to ENTER would be a lie the user could act on - so the root always
; reads 'Disk'. Inside a folder SI names it when the caller knows the name,
; and 'Folder' when it does not, which is only the Up case: naming that
; directory would need the GRANDparent's listing, i.e. a second whole mount
; to display a string (SPEC.md 22).
;
; The caption, the dock tile and the Task Manager row are the same 16 bytes
; (the instance's I_NAME, aimed at by fm_kinit), so all three follow.
;
; The screen is corrected by wm_title_set (SPEC.md 11.92) and nothing else -
; but not from here. [fm_tdirty] banks the WINDOW whose 16 bytes just moved,
; and the next locked repaint of it spends that through fm_title_flush,
; because this routine's callers are a mixed set: fm_go, fm_mount and fm_view
; hold the gfx lock, fm_kinit runs before the window is ever shown, and
; fmv_sync's rarest path reaches here from ld_run, which deliberately holds no
; lock across a mount. A pointer rather than a flag, so it can never be spent
; on the wrong window.
;
; It used to bank [fm_full] instead, which escalated the next fm_repaint from
; the content to the whole FRAME - the caption being the one part of a window
; a content repaint never touches. That worked, but it redrew the window
; whole, its listing and everything overlapping it, to correct 17 rows. And
; the frame is drawn BEFORE the mount that decides what the caption should
; say, which is what made a deferred escalation necessary at all; a strip the
; window redraws once it has decided has no such ordering.
; -----------------------------------------------------------------------------
; fm_settitle0: the same, with the `xor si, si` its callers
; spelt at the call (kernel size pass 14: it falls into the body)
fm_settitle0:
    xor si, si
fm_settitle:
    call kentc_di
    mov di, [fm_vinst]
    or di, di
    jz .out                     ; unowned window: nothing to retitle
    mov ax, [di+I_WIN]          ; inst_bind_win runs before KD_INIT, so this
    cmp ax, [fdlg_win]          ; is already valid on the very first call -
    je .cap                     ; and the CHOOSER's caption is fdlg_ttl, which
    mov [fm_tdirty], ax         ; no move changes: its strip is never owed
.cap:                           ; (SPEC.md 38.8), only the dock's 16 bytes
    add di, I_NAME              ; DI -> the 16 bytes the caption points at
    mov bx, [fm_vp]             ; (BX is banked)
    mov ax, fm_s_root           ; a root is 'Disk' whatever it was called...
%ifdef OS88_FAT32
    mov cx, [bx+FS_CWD]         ; (FS_CWD_TST through CX, which the KENT
    or cx, [bx+FS_CWDH]         ; frame banks and the copy reloads: -4)
%else
    FS_CWD_TST bx
%endif
    je .dflt
    mov ax, fm_s_folder         ; ...and a folder its name, else 'Folder' -
    or si, si                   ; the default in AX, which is dead here
    jnz .copy                   ; (kernel size pass 21, -1)
.dflt:
    xchg ax, si
.copy:
    mov cx, 15                  ; I_NAME is 16 bytes with a permanent NUL
    call fm_ncpy                ; at byte 15 (SPEC.md 29.1)
.out:
    jmp short fm_oncmd_x.out    ; a neighbour's kretc_di (size pass 21)

section .text                   ; DATA, so back to the kernel segment: cold code
                                ; reads it through DS (SPEC.md 2.6)


; =============================================================================
; The menu bar: fm_menus' command handler (SPEC.md 12.2/22)
; =============================================================================

; --- command ids -------------------------------------------------------------
; Contiguous WITHIN a menu, which is what makes fm_oncmd's base + item
; arithmetic work. They are internal constants with no on-disk or cross-
; module meaning, so a menu that gains an item simply renumbers what follows.
; SPEC.md 22.12 renumbered every one of these, which the paragraph above is
; the licence for: File gained a separator and Format, and Cut/Copy/Paste
; moved to an Edit menu of their own. FMC_CLOSEW went with the renumber - it
; had been kept at 7 only so that the ids below it would not shift, and that
; is not a reason when they are all shifting anyway.
FMC_OPEN    equ 0               ; File
FMC_MKDIR   equ 1
FMC_RENAME  equ 2
FMC_DELETE  equ 3
FMC_FSEP    equ 4               ; the RULE: a MENU_DIS item, so menu_hover can
                                ; never land on it and this id can never be
                                ; dispatched - but it occupies an item index,
                                ; so it needs an id and a fm_jmp entry all the
                                ; same, and that entry is a bare `ret` because
                                ; a body may not assume which surface picked it
FMC_COMPRESS equ 5              ; SPEC.md 22.22
FMC_UNCOMP  equ 6               ; SPEC.md 22.23 - the pair
%ifdef KERN_BIG
FM_NUT      equ 1               ; Uncompress To... (SPEC.md 22.23.6): 1 where
FMC_UNCTO   equ 7               ; it is in the menu, and every id after it
%else                           ; moves by it
FM_NUT      equ 0
%endif
FMC_CUT     equ 7 + FM_NUT      ; Edit
FMC_COPY    equ 8 + FM_NUT
FMC_PASTE   equ 9 + FM_NUT
FMC_NEWWIN  equ 10 + FM_NUT     ; Nav
FMC_OPENNEW equ 11 + FM_NUT
FMC_REFRESH equ 12 + FM_NUT
FMC_UP      equ 13 + FM_NUT
FMC_ROOT    equ 14 + FM_NUT
FMC_DRVA    equ 15 + FM_NUT
FMC_DRVB    equ 16 + FM_NUT
FMC_FORMAT  equ 17 + FM_NUT     ; Disk (SPEC.md 22.28) - the whole-volume
FMC_CLONE   equ 18 + FM_NUT     ; commands File carried until it was full
FMC_WIMG    equ 19 + FM_NUT
%ifdef OS88_IMG
FMC_DSEP    equ 20 + FM_NUT     ; the Disk menu's rule (FMC_FSEP's note)
FMC_MOUNT   equ 21 + FM_NUT     ; SPEC.md 18.101.5
FMC_UNMNT   equ 22 + FM_NUT
FM_NIMG     equ 3
%else
FM_NIMG     equ 0
%endif
FMC_PASTEIN equ 20 + FM_NUT + FM_NIMG   ; no menu CELL of its own: the context
                                ; menu's "paste into the folder under the
                                ; pointer" (SPEC.md 22.3), which the bar
                                ; cannot offer because the bar has no pointer.
                                ; It sits PAST every menu's range so no base +
                                ; item sum can reach it by accident.
FMC_COUNT   equ 21 + FM_NUT + FM_NIMG
; Ids are contiguous WITHIN a menu, which is what makes fm_oncmd's base + item
; arithmetic work, and they mean nothing outside this file - so a menu that
; gains an item simply renumbers what follows. SPEC.md 22.28 renumbered every
; one of them, the latest of several: Builtins left the bar (its three ids
; with it), as List / as Icons left the context menu (theirs too - the
; in-window button is fm_vflip and never had an id), and the Disk menu took
; Format, Clone and Write Image out of File.

; --- how much of the acting window did the command change? (SPEC.md 22.13) ---
; fm_docmd stamps FMD_ALL before every dispatch, so a body that says nothing -
; and a body somebody adds later - is repainted whole: the value a forgotten
; path inherits has to be the safe one (SPEC.md 11.96.2).
FMD_ALL     equ 0               ; the listing, the selection or the view mode
FMD_LINE    equ 1               ; the status line and nothing else
FMD_NONE    equ 2               ; not one pixel of THIS window - the command
                                ; posted work for another window entirely, or
                                ; found nothing to act on

FM_NMENUS   equ 4               ; = fm_menus' AM_COUNT, both builds
fm_menu_base:
    db FMC_OPEN, FMC_CUT, FMC_NEWWIN, FMC_FORMAT

; The jump table. Every entry records WHICH SIDE OF THE GFX LOCK it is on,
; because fm_oncmd runs under that lock and the lock is a non-recursive spin
; only the UI task releases (SPEC.md 7): an entry that called app_launch,
; files_open or ui_cmd would hang the machine permanently -
; no beep, no watchdog, no recovery. This is the single easiest mistake to
; make in this module, which is why the note is per line and not per file.
; fm_onkey_x's bare letters (SPEC.md 22), each the body of the menu command
; it shortcuts - and each ending in fm_onkey_x's own full repaint, which is
; why they are called from there and not entered through fm_docmd (whose
; FMD_LINE would draw N's prompt as a status line alone). Key, then body.
; The word after the end is Backspace's, which is tested before the case fold.
fm_keytab:
    db 'V'
    dw fm_vflip                 ; the view, toggled
    db 'N'
    dw fm_c_mkdir               ; New Folder's prompt
    db 'A'
    dw fm_c_drva                ; mount drive 0...
    db 'B'
    dw fm_c_drvb                ; ...or 1
    db 'R'
    dw fm_reload                ; re-list, without leaving the folder
fm_keytab_end:
fm_keyup:
    dw fm_c_up

fm_jmp:
    dw fm_c_open                ; inline (the loader is deferred; chdir is
                                ;         disk I/O under the lock, like
                                ;         Refresh already is)
    dw fm_c_mkdir               ; inline (arms the status-line editor)
    dw fm_c_rename              ; inline (arms it; the disk is touched at
                                ;         Enter, not here)
    dw fm_c_delete              ; inline (arms the CONFIRM line; likewise)
    dw fm_c_nop                 ; the separator - unreachable through the bar
                                ; (MENU_DIS), and a `ret` rather than a hole
                                ; because fm_docmd's bound is FMC_COUNT and
                                ; every id below it must land somewhere
    dw fm_c_compress            ; inline (reads, compresses and WRITES under
                                ;         the lock - the whole operation, like
                                ;         a clone's transfer, and it is what
                                ;         SPEC.md 12.8's bar is drawn for)
    dw fm_c_uncomp              ; inline (ditto, and with no module to fetch:
                                ;         the DECODER is resident, which is
                                ;         SPEC.md 22.23's whole asymmetry)
%ifdef KERN_BIG
    dw fm_c_uncto               ; inline (asks the image, then opens the Save
                                ;         box - SPEC.md 22.23.6)
%endif
    dw fm_c_cut                 ; inline (the clipboard is a memory write)
    dw fm_c_copy                ; inline (ditto)
    dw fm_c_paste               ; inline (disk I/O under the lock, like
                                ;         Refresh and navigation already are;
                                ;         SPEC.md 22.3)
    dw fm_c_newwin              ; POSTED - app_launch takes the lock (29.4)
    dw fm_c_opennew             ; POSTED - ditto
    dw fm_reload                ; Refresh: inline (fmv_load, like the button).
                                ; The body ITSELF - it was an fm_c_refresh
                                ; that was one `jmp fm_reload` (size pass 5)
    dw fm_c_up                  ; inline (fmv_sync + dsk_dotdot + fmv_load)
    dw fm_c_root                ; inline (fmv_load at the root)
    dw fm_c_drva                ; inline (fmv_load, drive 0)
    dw fm_c_drvb                ; inline (fmv_load, drive 1)
    dw fm_c_format              ; inline (probes the disk under the lock, like
                                ;         Refresh; arms the CONFIRM line, and
                                ;         the disk is WRITTEN at Enter -
                                ;         SPEC.md 22.12)
    dw fm_c_clone               ; inline (ditto, and the WHOLE transfer is at
                                ;         Enter too - SPEC.md 22.21.2)
    dw fm_c_wimg                ; inline (opens the file dialog, which is what
                                ;         fdlg_open exists to be called with
                                ;         the lock held - SPEC.md 38.6)
%ifdef OS88_IMG
    dw fm_c_nop                 ; the Disk menu's rule
    dw fm_c_mount               ; inline (opens the file dialog - Write
                                ;         Image's reason)
    dw fm_c_unmnt               ; inline (the image's module, then fmv_load
                                ;         of the host - SPEC.md 18.101.5)
%endif
    dw fm_c_pastein             ; inline (fm_c_paste with another target), forever
%if $ - fm_jmp != FMC_COUNT * 2
  %error "fm_jmp has one entry per FMC_* id, in id order"
%endif
section .cold                   ; ...and back to cold code


; -----------------------------------------------------------------------------
; fm_oncmd - AM_ONCMD for fm_menus (SPEC.md 12.2)
; in:  AL = item index, AH = menu index (0-based), SI = our window ptr,
;      BX = the menu set. gfx lock HELD, on the UI task, billed to the
;      instance - the W_ONCLICK contract verbatim.
; out: nothing (all registers preserved)
;
; (menu, item) collapses to one FMC_* and one near-indirect call. A single id
; space rather than a per-menu ladder is deliberate: it is what will let a
; context menu fire the same commands later without a second implementation
; of any of them.
;
; The window pointer is parked in .bss rather than kept in SI, because the
; handlers stage directory entries and call the disk, and SI is the staging
; register everywhere in this module. The closing repaint is NOT optional -
; the kernel does not repaint after an AM_ONCMD returns (SPEC.md 12.2).
; -----------------------------------------------------------------------------
fm_oncmd_x:
    call kentc_di               ; KENT: push ax..di






    mov [fm_cmdwin], si
    call fm_svp_set             ; the command acts on THIS window (SPEC 22.1)
    mov bl, ah
    xor bh, bh
    cmp bx, FM_NMENUS
    jae .out                    ; menu_relayout clamps the cell index to
                                ; AM_COUNT, so this cannot fire - it is what
                                ; keeps the table read in range anyway
    mov bl, [fm_menu_base+bx]   ; the menu's first id...
    add bl, al                  ; ...plus the item (menu_hover bounds AL by
                                ; the menu's own item count, SPEC.md 12)
    call fm_docmd
.out:
    jmp kretc_di

; -----------------------------------------------------------------------------
; fm_docmd - run one FMC_* against the published window and repaint it
; in:  BX = FMC_*, [fm_cmdwin] = the acting window, [fm_vp] published.
;      gfx lock HELD, on the UI task.
; out: nothing; clobbers AX, BX, CX, DX, SI, DI (both callers saved them)
;
; The bar (fm_oncmd) and the context menu (fm_rcmd) both land here, which is
; the entire point of the single FMC_* id space: every command has exactly
; one implementation and exactly one answer to "which side of the gfx lock
; is it on", so the per-entry comments in fm_jmp cover both surfaces at once.
; The closing repaint is not optional - the kernel does not repaint after an
; AM_ONCMD returns (SPEC.md 12.2), and a popup's command has no repaint of
; its own either - but HOW MUCH of the window it owes is the BODY's to say,
; and FMD_NONE is a real answer (SPEC.md 22.13). Timer, Bounce, Disk and both
; New Window commands only POST work that lands in another window entirely,
; and each was spending a full repaint of this one to say nothing had
; happened here: a white fill and some forty font_strs, about a second of
; visible redraw on the machine this is written for, immediately before the
; window they did launch was drawn over the top of it.
;
; What lets that be skipped is somebody else's invariant, twice. menu_drop
; puts its own rect back - save-under or wm_paint_dmg - and returns the
; chosen item BEFORE the command runs (SPEC.md 50.2), so nothing owes the
; popup's pixels to this repaint; and SPEC.md 59.5 moved the status line's
; verdicts out to the toast, so there is no clear-at-entry left for a skipped
; repaint to strand on screen.
; -----------------------------------------------------------------------------
; fm_sel_ok - is the acting window's selection a real row?
; out: CF=1 yes, and AX = the index with DI = the state block; CF=0 no.
;      AX and DI clobbered, which is what all five sites already did
;
; `cmp ax, [di+FS_N]` leaves CF=1 exactly when the index is BELOW the count, so
; the answer needs no instruction of its own - only the callers' `jae` becomes
; a `jnc`. 0xFFFF, which is "nothing selected", fails it like any other index
; past the end.
; -----------------------------------------------------------------------------
fm_sel_ok:
    mov di, [fm_vp]
    mov ax, [di+FS_SEL]
    cmp ax, [di+FS_N]
    ret

; -----------------------------------------------------------------------------
fm_docmd:
    cmp bx, FMC_COUNT
    jae .out
    shl bx, 1
    mov byte [fm_cmdchg], FMD_ALL   ; assume the whole window until a body
    call [fm_jmp+bx]            ; says otherwise. CALL r/m16 near-indirect:
                                ; 8086. The SAFE default, so a body that
                                ; forgets - or one added later - costs a
                                ; wasted repaint and never a stale window
                                ; (SPEC.md 11.96.2)
    mov si, [fm_cmdwin]
%ifdef REDRAWFULL
    jmp short .full             ; the reference build (SPEC.md 22.13): EVERY
%endif                          ; command repaints the whole window, which is
                                ; strictly more than the code below ever draws
                                ; - so "0 differing pixels" against it proves
                                ; the picture, not just the call count
    cmp byte [fm_cmdchg], FMD_NONE
    je .out                     ; nothing in THIS window moved: the command
                                ; acted on another one, or found nothing to
                                ; act on at all
    cmp byte [fm_cmdchg], FMD_ALL
    je .full                    ; the command changed the listing, the
    call fm_status_only         ; selection or the mode...
    jnc .out                    ; ...or it only put a PROMPT on the status
.full:                          ; line, which is one line of text. CF = 1 is
    jmp fm_repaint             ; 11.3's granularity refusal, same as always
.out equ fm_c_open.out   ; its neighbour's ret (kernel size pass 16)

; --- the command bodies ------------------------------------------------------
; Each is near-called by fm_docmd with the gfx lock held, may clobber
; anything (both of its callers saved it all), and draws nothing: fm_docmd
; repaints. A body may not assume WHICH surface picked it - the bar and the
; context menu (SPEC.md 12.4) reach every one of them.

fm_c_open:                      ; File > Open - the selection, if any
    call fm_sel_ok              ; 0xFFFF (no selection) also fails this
    jnc .none
    call fm_open_sel
    jc .out                     ; a folder re-listed us and owes the whole
.none:                          ; window; a package or a DOCUMENT opened
    jmp short fm_arm_sel.nw     ; somebody else's and changed NOTHING on
.out:                           ; this one - fm_open_sel's own answer, which
    ret                         ; is the same one fm_onclick reads on a
                                ; double-click (SPEC.md 22.13.2). It was the
                                ; [ld_pending] word here too, so File > Open
                                ; on a document carried the identical wasted
                                ; repaint; and FMD_LINE before that, while the
                                ; line still said 'Loading...' (SPEC.md 22.17)
                                ; NOTHING SELECTED lands on the same store: a
                                ; no-op draws nothing, which is what .none was
                                ; its own copy of

fm_c_mkdir:                     ; File > New Folder... - arm the editor
    mov al, 1                   ; (fm_edit_arm loads DI itself), by
    jmp short fm_arm_sel.arm    ; fm_arm_sel's near jump (kernel size pass 21)

fm_c_rename:                    ; File > Rename... - arm it on the selection
    mov al, 2
    jmp short fm_arm_sel
fm_c_delete:                    ; File > Delete - arm the CONFIRM line, and
    mov al, 3                   ; nothing else: the disk is touched at Enter
%ifdef FM_MSEL
    call fm_manyvp              ; DELETE of a set (SPEC.md 22.27): the line
                                ; asks about "N items", and +contents when a
    jnz fm_mdelarm              ; folder is among them
%endif
fm_arm_sel:
    ; Both modes need an entry to act on, and both capture it HERE rather
    ; than re-reading FS_SEL at commit time. fm_name is rewritten for every
    ; row the painter draws, so the confirm line could not otherwise even
    ; display the name it is asking about (SPEC.md 22).
    push ax
    call fm_sel_ok              ; 0xFFFF (no selection) also fails this
    jnc .none
    call fm_stage_onam          ; fm_onam + [fm_odir]
    cmp word [fm_ftype], 3      ; '..' is a way out of the folder, not a
    je .none                    ; thing in it: it renames and deletes like
.go:                            ; the no-selection case, silently (19.5)
    pop ax                      ; (fm_mdelarm's arm too, and fm_c_mkdir's
.arm:                           ; jump: one near `jmp` for the three, kernel
    jmp fm_edit_arm             ; size pass 21, -3)
.none:
    pop ax                      ; nothing selected: a no-op, like File > Open
.nw:                            ; (fm_c_open's too: kernel size pass 21)
    jmp fm_nw_none              ; - and a no-op draws nothing (22.13)
%ifdef FM_MSEL
fm_mdelarm:                     ; (Rename names the focus, as every one-name-
    push ax                     ; box command does)
    xor dx, dx                  ; DX = TWICE the entries it will delete,
    mov bx, fm_mw_cnt           ; bit 0 = a folder among them - a WORD count
    call fm_mwalk               ; (SPEC.md 22.6.4: a set runs past 255, and
    shr dx, 1                   ; the byte this was, under a `cbw`, went
    jz fm_arm_sel.none          ; negative at 128). DX = the count, CF = the
    mov al, 0                   ; folder bit; nothing but '..': a no-op
    adc al, al                  ; (`mov` writes no flag: AL = CF, 0 or 1)
    mov [fm_odir], al           ; ...'+contents' on the line
    xchg ax, dx                 ; AX = the count
    mov di, fm_onam             ; fm_onam is what the line SAYS: '5 items'
    call fm_utoa
    mov si, fm_s_items
    mov cx, 6
    call fm_ncpy
    jmp short fm_arm_sel.go     ; pop ax, and arm
%endif

; -----------------------------------------------------------------------------
; fm_fmt_ok - may the window whose block is in DI be formatted? (SPEC.md 22.12)
; in:  DI = a state block
; out: CF = 0 yes, CF = 1 no - and with a no, ZF = 1 when the volume is a
;      MOUNTED IMAGE's (OS88_IMG, SPEC.md 18.101.5), which is the one other
;      thing fm_bar_gate asks of the same row (kernel size pass 12: it looked
;      the row up a second time). All registers preserved.
;
; ONE stable, cheap fact - is this volume a floppy - and nothing that touches
; a disk, which is what makes this SPEC.md 47 rule 5's case: a GREYED item
; rather than a live one that refuses. It is the whole predicate:
; fm_bar_gate greys from it and fm_c_format re-asks it, so the thing that is
; offered and the thing that happens cannot drift (rule 2).
;
; What is deliberately NOT here is whether the medium can be READ. That is
; rule 3's case - the only test is doing the thing - so fm_c_format probes on
; the spot and reports, and an unreadable disk gets a toast rather than a
; greyed menu that cannot say why.
; -----------------------------------------------------------------------------
; fm_fmt_ok_vp: the same, with the `mov di, [fm_vp]` its callers
; spelt at the call (kernel size pass 14: it falls into the body)
fm_fmt_ok_vp:
    mov di, [fm_vp]
fm_fmt_ok:
    push bx                     ; (no AX: nothing below writes it - it was
                                ; banked anyway, kernel size pass 12)
                                ; NO TEST OF FS_MOK. It used to refuse a
                                ; volume that MOUNTED - "there is nothing here
                                ; to format, and erase this perfectly good
                                ; disk is a different feature with a different
                                ; question" - and the consequence was that
                                ; os8088 could format any disk except one of
                                ; its own (docs/FIELD-NOTES.md 17.2). The
                                ; different question is asked instead of being
                                ; declined: a mountable volume gets `ERASE and
                                ; format A: as 360K?` where an unreadable one
                                ; gets `Format A: as 360K?`, and Enter still
                                ; means yes and every other key no.
    mov bl, [di+FS_DRV]
    call dsk_vol_row_x
%ifdef OS88_IMG
    jc .free
%else
    jc .no
%endif
%ifdef OS88_DRIVERS             ; (kern_small: every row is BIOS)
    cmp byte [bx+DV_KIND], DVK_BIOS
  %ifdef OS88_IMG
    jne .img                    ; a driver-backed volume: its own driver owns
  %else
    jne .no
  %endif
%endif
    test byte [bx+DV_UNIT], 0x80    ; formatting it (SPEC.md 52.2), and this
    jz .out                     ; module cannot reach its geometry at all -
                                ; and a `test` leaves CF = 0, the yes
%ifdef OS88_IMG
.free:                          ; ...a no that is NOT an image: a BIOS hard
    inc bx                      ; disk's row, or a free row's BX = 0 - and
    jmp short .no               ; either + 1 is not 0, so ZF = 0
.img:
    cmp byte [bx+DV_CLASS], DRVC_IMG    ; ZF = 1: an image's volume
%endif
.no:
    stc
.out:
    pop bx
    ret

; -----------------------------------------------------------------------------
; fm_fmt_home - send every OTHER window on a formatted volume to its root
; in:  AL = the volume index just formatted; gfx lock HELD, UI task
; out: nothing (all registers preserved)
;
; Fallout from docs/FIELD-NOTES.md 17.2, and it did not exist before it: while
; a volume that MOUNTED could not be formatted, no window could be showing a
; folder on a disk about to be replaced - a Disk window on an unmountable
; volume is always at the root (SPEC.md 19.2). Now one can, and a sibling left
; holding FS_CWD after the format names a cluster that is free, or past the
; end of the volume entirely if the format shrank it.
;
; The acting window is SKIPPED because fm_edit_commit's own path already does
; all of this to it, and better: it re-lists there and then, where a sibling
; only takes the FS_DIRTY debt and spends it when it is looked at (22.8) - a
; re-list is a MOUNT, and there may be three of them.
;
; The caption is written here rather than through fm_settitle, which reads the
; PUBLISHED window ([fm_vp]/[fm_vinst]) and would have to be aimed at each
; sibling in turn. 'Disk' is fm_settitle's own answer for a root, and
; wm_title_set with AX = 0 is fm_title_flush's - the bytes the caption already
; points at have changed underneath it (SPEC.md 11.92).
; -----------------------------------------------------------------------------
fm_fmt_home:
    call kentc_di               ; KENT: push ax..di





    mov dl, al
    call fmv_ifirst
    jc .done
.scan:
    mov di, [si+I_SPTR]
    cmp di, [fm_vp]
    je .next                    ; the acting window: its caller owns it
    cmp byte [di+FS_DRV], dl
    jne .next
%ifdef OS88_FAT32
    mov ax, [di+FS_CWD]         ; (FS_CWD_TST through AX, which the walk
    or ax, [di+FS_CWDH]         ; never reads and the KENT frame banks: -4)
%else
    FS_CWD_TST di
%endif
    je .next                    ; already at the root, so the caption is right
                                ; and only the listing is stale - which is the
                                ; ordinary shape a sibling is left in by any
                                ; write, and fmv_bcast is about to hand it the
                                ; new one for free
    xor ax, ax
    mov [di+FS_CWD], ax
%ifdef OS88_FAT32
    mov [di+FS_CWDH], ax
%endif
    mov [di+FS_SCRL], ax        ; indices into a listing that no longer
    dec ax                      ; describes anything
    mov [di+FS_SEL], ax
    mov byte [di+FS_DIRTY], FSD_CACHE
    call fm_owed                ; ...and it may be the FRONT window, where
                                ; waiting for a focus change means waiting for
                                ; a click that never comes (22.8, 13.13)
    push si                     ; (CX is banked and nothing here keeps it)
    mov bx, [si+I_WIN]
    lea di, [si+I_NAME]         ; the 16 bytes the caption, the dock tile and
                                ; the Task Manager row all point at (29.1)
    mov si, fm_s_root
    mov cx, 15
    call fm_ncpy
.titled:
    xor ax, ax
    KDOOR wm_title_set
    pop si
.next:
    call fmv_inext
    jnc .scan
.done:
    jmp kretc_di

fm_c_format:                    ; File > Format Disk... (SPEC.md 22.12)
    call fm_fmt_ok_vp           ; the greying is the primary answer; this is
    jc .no                      ; the belt, because a body may not assume
                                ; which surface picked it
    ; THE IMAGE COMES FIRST (SPEC.md 2.8.5), before the probe touches the
    ; drive, because the probe reads the disk that is IN it and the module is
    ; on the system disk. Where the two are the same drive - one floppy - the
    ; user is asked to swap; where they are not, or where the image is still
    ; loaded from a previous format, this is six compares and nothing is asked.
    call dskw_fmt_load          ; diskw.inc's own wrapper, which is this bank,
    jnc fm_fmt_go               ; this `mov al` and this call, already written
    and word [fm_swapwho], 0    ; ...and if it could not: the swap prompt
                                ; at step 0 (fm_fmtstep, the byte after) on
                                ; the FORMATTER's behalf (SPEC.md 22.21.4).
                                ; .bss arrives as whatever was in memory, so
                                ; both bytes are written by whoever arms the
                                ; prompt rather than trusted from last time -
                                ; as one word (kernel size pass 14, -4).
                                ; DI is still the block: dskw_fmt_load banks
                                ; AX alone and mod_need preserves the rest
.swap:                          ; (fm_c_clone's swap prompt too)
    mov al, 6
.arm:                           ; ONE near `jmp` for the four arms of this
    jmp fm_edit_arm             ; block: fm_fmt_go's, fm_c_clone's and
                                ; fm_clone_go's come here short (kernel size
                                ; pass 21, -5)
.no equ fm_fmt_go.no   ; its neighbour's ret (kernel size pass 16)

; -----------------------------------------------------------------------------
; fm_fmt_go - probe the disk in the drive and ask (SPEC.md 22.12)
;
; A label of its own because the swap prompt's second Enter arrives here too,
; with the target disk newly inserted - so what used to be the tail of
; fm_c_format is now the half that runs once the IMAGE is known to be here.
; -----------------------------------------------------------------------------
fm_fmt_go:                      ; the image is here; the drive is the user's
    call fmv_sync_x             ; stand on THIS window's volume. It may or may
                                ; not mount - both are formattable now (22.12)
                                ; - and either way [disk_drive] is left naming
                                ; it, because disk_mount sets that before it
                                ; validates anything and its failure path does
                                ; not undo it (SPEC.md 18.3)
    call dskw_fmt_probe         ; [fm_fmtrow] = the format this medium can
    jc .bad                     ; take and [fm_fmtalt] the other size Space
                                ; offers (18.96.4), the image's own stores;
                                ; or CF=1 with AX = FERR_*. READS ONLY, so a
                                ; refusal here has changed nothing at all
    mov al, 5                   ; ...and ask, with the size in the question
    jmp short fm_c_format.arm
.bad:
    jmp fm_sayerr               ; an unreadable medium is a verdict about what
.no:                            ; just happened, so it is a toast (60.5) - and
    ret                         ; nothing is armed, so the window is left
                                ; exactly as it was (a tail call: size pass
                                ; vsp1, -1 where fm_sayerr is in short reach)

; -----------------------------------------------------------------------------
; fm_c_clone - File > Clone Disk... (SPEC.md 22.21)
;
; fm_c_format's shape, and deliberately: THE IMAGE COMES FIRST (SPEC.md 2.8.5),
; before anything touches the drive, because what the operation is about is the
; disk in it and the code is on the system disk. Where the two are one drive
; the user is asked to swap; where they are not, or where DISKOPS.DRV is still
; loaded from a previous clone, this is six compares and nothing is asked.
; -----------------------------------------------------------------------------
; fm_cloneok - may this window's volume be cloned or imaged NOW? CF=0 yes, with
; DI = [fm_vp]: a BIOS floppy (fm_fmt_ok) and no clone or join already holding
; [clo_seg]. Clone Disk's and Write Img's one head (size pass 8)
fm_cloneok:
    call fm_fmt_ok_vp
    jc .r
    cmp word [clo_seg], 1       ; CF=1 exactly when the word is 0 - free...
    cmc                         ; ...so CF=1 now means busy
.r:
    ret

fm_c_clone:
    call fm_cloneok             ; THE SAME predicate Format greys from - "this
    jc .no                      ; window's volume is a BIOS floppy" is exactly
                                ; what a clone needs too, so the two items can
                                ; never disagree about one disk (SPEC.md 47
                                ; rule 2) - and a clone ALREADY running is
                                ; refused before anything is read: nothing gates the
                                ; bar on FS_EDIT, so a second Disk window can
                                ; pick this item while the first is sitting at
                                ; a prompt with a live claim (SPEC.md 22.21.2)
    call clo_need
    jnc fm_clone_go
    mov word [fm_swapwho], 1    ; ...and if it could not: the swap prompt at
                                ; step 0 (the byte after), asking for the
                                ; system disk on the CLONER's
                                ; behalf (SPEC.md 22.21.4). DI is still the
                                ; block: clo_need preserves every register
    jmp short fm_c_format.swap  ; mode 6, as Format's
.no equ fm_cloneok.r            ; its neighbour's ret (kernel size pass 21)

; -----------------------------------------------------------------------------
; fm_clone_go - the image is here; probe, plan and ask (SPEC.md 22.21)
;
; A label of its own because the swap prompt's second Enter arrives here too -
; fm_fmt_go's reason exactly.
; -----------------------------------------------------------------------------
fm_clone_go:
    ; A MOUNT and not an fmv_sync (SPEC.md 22.21.4). The user may have just
    ; swapped a disk in for the module, and fmv_sync's "we are already
    ; standing here" early-out compares (drive, cwd) - which have not moved -
    ; and would hand the cloner the PREVIOUS disk's BPB as this one's
    ; geometry. It may or may not mount, and both are cloneable: the whole
    ; point of a sector copy is that the file system is never consulted.
    call fmv_hload_vp           ; (DI survives it; AL is re-read, the mount
    mov al, [di+FS_DRV]         ; having recorded where it really landed)
    mov ah, [dsk_mntok]         ; ...and THE MOUNT'S OWN VERDICT, which is the
                                ; global fmv_take records into FS_MOK: whether
                                ; the BPB has already answered the geometry
                                ; question (SPEC.md 18.99.5)
    mov dl, CLV_START
    call clo_call               ; CF=1 with AX = CERR_*; READS ONLY until the
    jc fm_clone_bad             ; user agrees, so a refusal has changed nothing
    mov al, 7                   ; - and the refusal's whole body is a `ret`
                                ;   away, so this is a tail jump
    jmp short fm_c_format.arm

; =============================================================================
; File > Compress / Uncompress (SPEC.md 22.22, 22.23) - both are the module
; =============================================================================
; ONE THUNK FOR TWO VERBS, and the module tells them apart by the command id
; fm_docmd enters a body with: BX = FMC_* * 2, which neither fmv_sync_x nor
; mod_need disturbs. Everything else - the selection test, the sizing, the
; claims, the reads, the package arithmetic, both containers, every verdict -
; is in the image (SPEC.md 20.15), and what this keeps resident is exactly
; what the image cannot reach: fmv_sync_x, mod_need and its one refusal,
; mod_drop, fmv_bcast, and the window's own account of what it owes (SPEC.md
; 22.13). The image is the CLONER's (20.15.3), so `mod_need` fetches
; DISKOPS.DRV.
;
; Uncompress used to be resident - 445 bytes of it - on the argument that
; expanding needs no module. It needs no ENCODER; it needs a claim, a read, a
; write and four verdicts, and those are the same bytes whichever way the file
; is going. What a machine without its system disk loses is a verb that says
; `No disk` instead of expanding a file, on a machine that could not have
; launched anything off that file's disk either.
;
; THE THREE ANSWERS the module gives are one register pair: CF=0 the file
; changed and the image has said the ratio or the word; CF=1 with AX = 0 it
; refused and has said why; CF=1 with AX != 0 a FERR_*, said here off
; fm_errtab, because the image has no copy of that table and does not want one.
fm_c_compress:                  ; ...and fm_c_uncomp: ONE body, which fm_jmp
fm_c_uncomp:                    ; names twice
%ifdef KERN_BIG
fm_c_uncto:                     ; ...three times on kern_big (SPEC.md 22.23.6)
%endif
    mov di, [fm_vp]             ; fmv_sync_x takes the state block in DI, and
    call fmv_sync_x             ; act in OUR folder (SPEC.md 22.1). fm_docmd
                                ; hands a body nothing in DI: the old shape
                                ; reached this line through fm_sel_ok, which
                                ; loaded it, and without the load the sync
                                ; mounted a drive read off the stack
    call clo_need               ; the compressor rides in the cloner's image
    jc .nomod                   ; (SPEC.md 20.15.3)
    mov dx, bx                  ; FMC_COMPRESS*2 or FMC_UNCOMP*2: the module
    call far [CMZFP]            ; reads DL - and makes the selection test
                                ; itself, which is why there is none here
    pushf
    push ax
    call fm_cldrop              ; ...and the image goes back on EVERY path,
    pop ax                      ; including the ones that said nothing -
    popf                        ; UNLESS a claim is live: an armed clone or
                                ; join owns the image (fm_clone_bad's rule,
                                ; and its own tail)
    jnc .done
    or ax, ax
    jz .none                    ; it has already spoken
.say:
    call fm_sayerr
.none:
    jmp fm_nw_none              ; nothing moved, so nothing to draw
.done:
    call fmv_bcast              ; every window showing this folder re-lists
    mov byte [fm_cmdchg], FMD_ALL
    ret
.nomod:
    mov al, FERR_NODISK         ; 'No disk' - the SAME words the cloner uses
    jmp short .say              ; when ITS image cannot be fetched, for the
                                ; same cause: mod_need goes to [dsk_bootvol]
                                ; and only there. Off fm_errtab, whose row 1
                                ; is exactly that string

; -----------------------------------------------------------------------------
; fm_toast_hdr - say what is staged in fm_hdrbuf, as a toast (SPEC.md 59)
; out: nothing; AX and SI clobbered, which both sites already did
;
; NOT `push cs`: this is `.cold` (SPEC.md 2.6), so CS here is COLD_SEG and the
; buffer is KERNEL_SEG - which is what DS holds (SPEC.md 2.6 rule 2), so the
; segment copy is `push ds`. CX = 0 is TOAST_TICKS, the default life.
;
; fm_toast_si is the same with SI = the string (a TOASTSTR, kernel segment):
; fm_editkey's swap refusal, which went through toast_say and a table of its
; own for this (kernel size pass 21, -9)
; -----------------------------------------------------------------------------
fm_toast_hdr:
    mov si, fm_hdrbuf
fm_toast_si:
    push cx
    push es
    push ds
    pop es
    xor cx, cx
    KDOOR toast_show
    pop es
    pop cx
    ret

; -----------------------------------------------------------------------------
; fm_saycl - say a CLONE verdict, AL = the code (SPEC.md 18.99)
; out: nothing (BX and CX preserved)
; -----------------------------------------------------------------------------
fm_saycl:
    push bx
    mov bx, fm_clotab
    jmp short fm_sayerr.tab

; fm_sayerr - ...and a FILE verdict, AL = its FERR_*, off fm_errtab. The four
; sites that said one inline were ten bytes each (size pass 8)
;
; THE TWO TABLES ARE ONE LENGTH, so the bound and CX's bank are said once,
; after the join (kernel size pass 23, -4)
%if CLO_NERR != FM_NERR
  %error "fm_sayerr.tab bounds fm_clotab and fm_errtab with one count"
%endif
fm_sayerr:
    push bx
    mov bx, fm_errtab
.tab:                           ; (a local: entered with BX banked, so the
    push cx                     ; balance walker follows it from both entries)
    mov cx, FM_NERR
    call ct_toast_say
    pop cx
    pop bx
    ret

; -----------------------------------------------------------------------------
; fm_clone_bad - a cloner refusal, said and cleaned up (SPEC.md 22.21.2)
; in:  AX = CERR_*
; out: nothing; every register but AX preserved
;
; Shared by the two places a refusal can arrive before anything is armed -
; fm_clone_go's probe and fm_img_done's Write Img (SPEC.md 18.99.8) - and it
; is a proc rather than two copies because the SECOND copy is what made
; kern_small's cold segment cross a rung (docs/KERNEL-MEMORY.md).
; -----------------------------------------------------------------------------
fm_clone_bad:
    call fm_saycl               ; a verdict about what just happened, so it is
                                ; a toast (SPEC.md 59.5) - and nothing is
                                ; armed, so the window is left as it was
fm_cldrop:                      ; (fm_c_uncto's entry: AL and flags clobbered)
    cmp word [clo_seg], 0       ; ...and the image goes back HERE, because no
    jne .armed                  ; mode was armed and fm_edit_end will therefore
    jmp clo_drop               ; never be reached with one to drop it from
.armed equ fm_cloline.out       ; ...a neighbour's ret (kernel size pass
                                ; 16; fm_cloline's since pass 21, which gave
                                ; fm_c_clone's to fm_cloneok's) - UNLESS a
                                ; claim is live, which is
                                ; CERR_BUSY and means ANOTHER
                                ; window's mode 7 is armed and owns the image.
                                ; Freeing it there leaves that prompt needing
                                ; the system disk for its next status line
                                ; (SPEC.md 22.21.2)

; -----------------------------------------------------------------------------
; fm_cloline - CLV_LINE, and an EMPTY line if the image cannot be had
; in:  AL = which line, DI = the buffer; clo_call's contract otherwise
; out: the buffer terminated on both paths
; clobbers: DL and clo_call's
;
; clo_call answers CF=1 with AX = CERR_* when DISKOPS.DRV cannot be re-read
; (SPEC.md 18.99.7), and on that path clo_line never runs - so DI is untouched
; and the buffer still holds whatever the PREVIOUS line put there, which
; fm_stat_row then draws as if it were this one's.
; -----------------------------------------------------------------------------
fm_cloline:
    mov dl, CLV_LINE
    call clo_call
    jnc .out
    mov byte [di], 0
.out:
    ret

; -----------------------------------------------------------------------------
; fm_clone_res - a clone ENDED: say what happened and re-list (SPEC.md 22.21.3)
; in:  AL = CLA_DONE / CLA_STOP / CLA_ERR, AH = CERR_* when it is CLA_ERR,
;      BL/BH = the source and target volumes when it is CLA_DONE; gfx lock
;      held, [fm_vp] published
; out: nothing; the mode is ended and the acting window owes a full repaint
;
; **fm_edit_end FIRST, before the re-list**, because that is what frees the
; cloner's claim and drops its image (SPEC.md 22.21.2) - and what follows is a
; mount, which wants the heap back.
; -----------------------------------------------------------------------------
fm_clone_res:
    call kentc_di
    push ax                     ; the outcome and its code...
    push bx                     ; ...both banked across a teardown that spends
    cmp al, CLA_DONE            ; every register it likes
    jne .noverdict
    mov di, fm_hdrbuf           ; 'Cloned A: to B:' is staged WHILE THE IMAGE
    mov al, 2                   ; IS STILL LOADED (SPEC.md 22.21.3), which is
    call fm_cloline             ; before fm_edit_end below and therefore before
.noverdict:                     ; the drop. fm_hdrbuf is free by now and
    call fm_edit_end            ; toast_show copies out of it
    pop bx                      ; ...and THIS is what frees the claim and drops
    pop ax                      ; DISKOPS.DRV (SPEC.md 2.8.3). AX and BX now
                                ; stand to the end: fm_fmt_home and fm_mount
                                ; are ladder routines that keep every register
                                ; (kernel size pass 18, -2: they were banked a
                                ; second time round the pair)
                                ; EVERY outcome that got as far as CLV_START
                                ; re-lists, Esc included: clo_geom published
    cmp al, CLA_DONE            ; the clone's geometry before a sector moved
    jne .relist                 ; and clo_free hands back the CLAIM and not
    push ax
    mov al, bh                  ; [disk_spt]/[disk_heads]/[dsk_totsec], so the
    call fm_fmt_home            ; mount below is the only thing that puts them
    pop ax
                                ; back (SPEC.md 18.99.5) - and a half-cloned
                                ; target is a changed volume besides. On
                                ; success every window on the TARGET goes to
                                ; its root: its FS_CWD names a cluster on a
                                ; disk that no longer exists. A same-drive
                                ; clone has one volume, so this call covers
                                ; both ends
.relist:
    mov di, [fm_vp]             ; fm_mount: the ROOT, re-listed and titled -
    mov dl, [di+FS_DRV]         ; 'Disk' is the one name fm_settitle can always
    call fm_mount               ; derive, and the volume is a new one now
    cmp al, CLA_DONE
    je .said
    cmp al, CLA_STOP
    je .out                     ; the user said it, so nothing is said back:
                                ; a verdict is a report of what happened, and
                                ; nothing did (SPEC.md 59.5). The re-list above
                                ; still ran, because the GEOMETRY happened
    mov al, ah                  ; CLA_ERR: AH is the code, and four of the six
    call fm_saycl               ; strings are the FERR_* table's own
    jmp short .out
.said:
    call fm_toast_hdr           ; SPEC.md 59.6's reasoning at its strongest: a
                                ; clone is minutes of floppy the user stood
                                ; over, sometimes with a swap in the middle, so
                                ; the success is worth saying and not only the
                                ; failure
.out:
    jmp kretc_di

%ifdef OS88_IMG
; -----------------------------------------------------------------------------
; fm_imgcall - one of DISKOPS.DRV's image verbs, its refusal said, the image
;              dropped (SPEC.md 18.101)
; in:  DL = CLV_MOUNT / CLV_UNMNT / CLV_UNMNTW; clo_call's contract otherwise
; out: CF = 1 only when the image could not be read, or a clone or join holds
;      [clo_seg] and the verb was refused CERR_BUSY (both said here); every
;      other answer the verb has said itself
; clobbers: clo_call's, and AL
;
; A mount OUTLIVES the image (its claim is MEM_K_IMG and not [clo_seg]), so
; the module goes back the moment the verb returns - unless a clone or a join
; holds it, whose drop is not counted and is left to theirs. That is
; fm_cldrop exactly, and the refusal is fm_clone_bad exactly (the toast, then
; the same drop), so this is the two of them and a carry (kernel size pass
; 12: it was its own pushf-banked copy of both, 22 bytes against 10).
;
; The success CF is fm_cldrop's, and it is 0: a held image leaves through the
; `cmp` of a live word with 0, and a drop's last flag is mem_free_x RELEASING
; the module's claim (mod_free_row), which a claim mod_need made cannot fail.
; fm_c_unmnt is the only caller that reads it.
;
; fm_mnt_done_x - Mount Image...'s Open box answered (fdlg_open's completion
; contract, SPEC.md 38.6): SI = the requester window; the file's volume
; mounted and its folder current. The verb aims [fm_vp] at the requester
; itself (fm_img_done_x's reason), first thing once the image is in. It FALLS
; INTO fm_imgcall and banks nothing: a completion proc owes the chooser no
; register ("the callback owes us nothing", fdlg_reap_x's commit - which
; keeps ES and BP itself and leaves through its own frame). It was eleven
; bytes of kentc_di / kretc_di round the same call (kernel size pass 12).
; -----------------------------------------------------------------------------
fm_mnt_done_x:
    mov dl, CLV_MNTDLG
fm_imgcall:
    call clo_call               ; CF = 1 only when the image cannot be read:
    jnc fm_cldrop               ; AL = CERR_NOMOD - or CERR_BUSY, refused
    call fm_clone_bad
    stc
    ret

; -----------------------------------------------------------------------------
; fm_c_mount - Disk > Mount Image... (SPEC.md 18.101.5): Write Image's dialog,
;              with its own completion proc. fm_c_unmnt - Disk > Unmount Image
; -----------------------------------------------------------------------------
fm_c_mount:
    mov di, [fm_vp]
    mov ax, fm_mnt_done_x
    jmp short fm_c_dlg          ; ...Write Image's dialog from its window test

fm_c_unmnt:
    mov dl, CLV_UNMNTW          ; THIS window's volume, which the verb reads
    call fm_imgcall             ; off [fm_vp] itself (kernel size pass 12):
    jc fm_c_dlg.no              ; greyed unless it is an image's (fm_bar_gate),
    mov dl, [disk_drive]        ; and the verb asks again. ...and the window
    jmp fm_mount                ; goes to the root of the HOST: the volume it
                                ; showed is gone

%endif

; -----------------------------------------------------------------------------
; fm_c_wimg - Disk > Write Image... (SPEC.md 18.99.8)
;
; The one command in this file that starts with a DIALOG. There is nothing to
; probe first: the disk in the drive is about to be overwritten, so what it
; currently holds is not a question worth asking, and the geometry to write
; with comes from the IMAGE rather than from the platter. So the first thing
; that happens is "which file", and everything else is decided in the
; completion proc.
;
; **DISKOPS.DRV is not loaded here**, and that is deliberate: a cancelled dialog
; calls nothing back (SPEC.md 38.2 - fdlg_reap_x's close half, no commit), so an image
; loaded on this side would be left resident with nothing to drop it. The
; completion proc loads it, which costs a disk read the user is already
; standing over.
; -----------------------------------------------------------------------------
fm_c_wimg:
    call fm_cloneok             ; the same predicate Format and Clone grey
    jc fm_c_dlg.no              ; from - a BIOS floppy, and nothing else - and
                                ; the same refusal a running clone earns there
                                ; (SPEC.md 22.21.2): this one would open a
                                ; dialog first and only discover it in the
                                ; completion proc
%ifdef OS88_IMG                 ; (kern_small has no fm_c_mount, and there the
                                ; AX form below would be a byte for nothing)
    mov ax, fm_img_done_x       ; the COLD body: wm_pkgcall dispatches a
                                ; kernel window's completion proc (SPEC.md
                                ; 38.6) into `.cold` (SPEC.md 2.6.3), and
                                ; drv_dlg_done_x is armed the same way
fm_c_dlg:                       ; AX = the completion proc, DI = [fm_vp]:
                                ; fm_c_mount's entry too, with its own proc
    call fmv_winof              ; BX = this block's window; CF=1 = no live
    jc .no                      ; record owns it, which fdlg_open would refuse.
    xchg ax, di                 ; AX is fmv_winof's to keep, so the proc
                                ; rides it there
%else
fm_c_dlg:
    call fmv_winof
    jc .no
    mov di, fm_img_done_x
%endif
    xor si, si                  ; no default name: SPEC.md 38.10's remembered
    xor al, al                  ; one is the better answer here
    call fdlg_open_x            ; near - fdlg.inc is `.cold` too
    jmp fm_nw_none              ; ...and NOT ONE PIXEL of this window is
.no equ fm_cloline.out          ; its neighbour's ret (kernel size pass 16)

fm_img_done_x:
                                ; owed: what changed is a modal dialog that
                                ; drew itself, and a repaint would land on top
                                ; of it (SPEC.md 22.13). NOTHING IS BANKED: a
                                ; body may clobber anything (fm_docmd's note)
; -----------------------------------------------------------------------------
; fm_img_done - the file dialog answered (SPEC.md 18.99.8)
; in:  AL = 0 the OPEN form (Write Img) / 1 the SAVE form (Clone to an image,
;      or Uncompress To...'s target - SPEC.md 22.23.6, opened by the image),
;      DX:CX = the chosen file's size, [fdlg_name] = the name. The gfx lock is
;      held and the dialog is already down; the FILE's volume is mounted and
;      its folder is current, which is what the dialog left behind and what
;      both halves below depend on.
; out: nothing
;
; ONE completion proc for all three, because the MODE tells them apart and
; only one dialog can ever be up (SPEC.md 38.2) - and the image tells the two
; SAVEs apart by whether a claim is live. A cancelled dialog does not arrive
; here at all.
; -----------------------------------------------------------------------------
    call kentc_di               ; KENT: push ax..di





    call fm_svp_set             ; SI = the REQUESTER window, the callback's
                                ; contract (SPEC.md 38.6) - and [fm_vp] is
                                ; re-aimed at ITS view FIRST, because the
                                ; dialog's teardown repaints whatever sat
                                ; under it BEFORE this callback runs, and any
                                ; Disk window's W_PAINT republishes [fm_vp]:
                                ; with two Disk windows open it could name
                                ; the WRONG one here
                                ; THE NAME IS NOT COPIED HERE ANY MORE: the
                                ; image copies [fdlg_name] into clo_fnbuf
                                ; itself (clo_fnget), so DX:CX - the size, the
                                ; only thing that says which floppy an image
                                ; is a picture of - arrives untouched
    or al, al
    jnz .save

    ; --- the OPEN form: Write Img ------------------------------------------
    call clo_need               ; loaded HERE, not before the dialog: a cancel
    jc .nodrv                   ; never comes back to drop it
    call fm_vpdrv
    mov bx, dx                  ; **BX:CX, NOT DX:CX** - DL is the verb, and
    mov dl, CLV_WIMG            ; writing it over the size's high half turns
    call clo_call               ; 737,280 into 344,064 and refuses a perfectly
                                ; good 720KB image as 'Not a disk image'.
                                ; Measured, exactly that way round
    jc .bad
.arm:
    mov al, 7                   ; ...and the confirmation, in the cloner's own
    call fm_edit_arm            ; mode (SPEC.md 22.21.1)
    jmp short .paint            ; ...drawn by the shared tail below

    ; --- the SAVE form: Clone Disk with an image as the target, or the join
    ; Uncompress To... asked for (SPEC.md 22.23.6) ---------------------------
    ; A CLONE's prompt is still armed and its claim still live - the dialog
    ; was opened from inside CLV_KEY and nothing has ended the mode - so this
    ; is the same operation resuming, and it runs to completion here. The
    ; image tells the two apart by that claim: none is the join's.
    ;
    ; CF=1 (the image could not be had) is the JOIN's alone: an armed clone
    ; holds DISKOPS.DRV, and mod_need on a loaded module cannot fail. So it is
    ; said as the refusal it is, with nothing armed and the image dropped.
.save:
    mov dl, CLV_SAVED
    call clo_call               ; AL = CLA_*, exactly as a keystroke answers
    jc .bad
%ifdef KERN_BIG
    cmp al, CLA_LINE            ; the join stopped at a part on a floppy that
    je .arm                     ; is not in: the cloner's prompt mode asks
    cmp al, CLA_JDONE           ; ...or it ended, its verdict said and its
    je .jdone                   ; claim freed
%endif
    call fm_clone_res

    ; ONE tail, and it is a REPAINT for both halves. Nothing here can get
    ; away with less: fdlg_reap_x closes the dialog before it calls back
    ; (SPEC.md 38.6), so what this window owes is the rectangle the dialog was
    ; covering - which is the whole of it or none of it, and 11.3's
    ; granularity refusal answers that the same way a mount does. The prompt
    ; the OPEN half just armed rides along in it.
.paint:
    call fmv_winof_vp           ; SI = the window, which nothing here had put
    jc .out                     ; there
    call fm_repaint_bx
    jmp short .out
.nodrv:
    mov ax, CERR_NOMOD          ; DISKOPS.DRV is on the system disk, and it is
.bad:                           ; not in the boot drive (SPEC.md 18.99.7)
    call fm_clone_bad           ; AX = CERR_*; nothing is armed, so the window
.out:                           ; is left exactly as it was
    jmp kretc_di
%ifdef KERN_BIG
.jdone:
    call clo_drop               ; nothing is armed, so nothing else will
    call fmv_bcast              ; the target's windows re-list
    jmp short .paint
%endif

fm_c_cut:                       ; File > Cut - the selection, onto the
    mov al, FCP_CUT             ; clipboard (SPEC.md 22.3)
    SKIPF2                      ; (test ax, imm16 over the mov al: AL kept -
fm_c_copy:                      ; kernel size pass 15)                      ; File > Copy
    mov al, FCP_COPY
fm_c_clip:
    mov di, [fm_vp]
%ifdef FM_MSEL
    call fm_many                ; a SET goes on as a list (SPEC.md 22.27)
    jnz fm_armset
%endif
    mov bx, [di+FS_SEL]
.arm:                           ; (fm_dgarm's too: kernel size pass 21)
    jmp fcp_arm                 ; CF=1 = nothing selected, or '..': a no-op,
                                ; like every other command with nothing to act
                                ; on.  Tail call - filecp.inc's `.cold` is
                                ; this file's, so it is near

%ifdef FM_MSEL
fm_mw_rec:                      ; Copy's list: the next record, at ES:[fcp_lcnt],
    push di                     ; is the operation record's own (type word,
    mov di, [fcp_lcnt]          ; 13-byte name) - filecp.inc's fcp_lnext
    mov si, fm_ftype            ; copies it back whole
    mov cx, 15
    rep movsb
    pop di
    add word [fcp_lcnt], 16     ; (CF = 0: 1,024 records are 16KB)
    ret

fm_mw_1st:                      ; the walk's FIRST entry, in AX: a stop
    stc
    ret

; fm_armset - put the acting window's whole SET on the clipboard, as THE
; LIST (filecp.inc, SPEC.md 22.27). Its first entry is armed by fcp_arm, as
; one entry always is - which also frees any list there was - and the list
; holds every entry, that one included.
; in:  AL = FCP_COPY or FCP_CUT; DI = [fm_vp]
; out: CF = 1 refused - a paste is running (it walks the list there is), the
;      set held nothing but '..' (the clipboard as it was), or the heap could
;      not hold 1KB (the clipboard empty). Clobbers AX, BX, CX, DX and SI:
;      its two callers are a command body (fm_c_clip, which fm_docmd lets
;      clobber anything) and fm_drag's arm (fm_dgarm, inside fm_drag's
;      kentc_di, and nothing after it reads a register), so it banks nothing
;      (kernel size pass 11)
fm_armset:
    cmp byte [fcp_busy], 0
    stc
    jne .out
    push ax
    mov bx, fm_mw_1st
    call fm_mwalk               ; CF = 1 and AX = the first entry, or none
    cmc
    xchg ax, bx                 ; BX = that index
    pop ax
    jc .out
    call fcp_arm
    push es
%ifdef DSK_BIGDIR
    mov ax, [di+FS_N]           ; a record of 16 bytes for every entry the
    mov cl, 6                   ; set COULD hold - 64 a KB, and one over. It
    shr ax, cl                  ; was a fixed 1KB, which was 64 records and
    inc ax                      ; the whole of a 64-entry listing; past that, a
                                ; big set ran fm_mw_rec off the end of the
                                ; claim (SPEC.md 22.6.4). 16KB at the 1,024
                                ; ceiling, PURGEABLE and only while a Cut or
                                ; Copy of a set is on the clipboard
%else
    mov ax, 1                   ; 64 records of 16 bytes
%endif
    mov bx, MEM_P_FLIST         ; PURGEABLE at MED: its zero is an empty
    call mem_claim_x            ; clipboard, which Paste already handles
    jc .none
    mov [fcp_lseg], dx
    mov es, dx
    mov bx, fm_mw_rec
    call fm_mwalk               ; (CF = 0: fm_mw_rec never stops it)
    jmp short .pop
.none:
    mov byte [fcp_cbop], FCP_NONE
.pop:
    pop es
.out:
    ret

; fm_dgarm - a drag's clipboard (SPEC.md 22.27): the whole SET when the press
; is on one of its members and the row alone otherwise, and a COPY when Ctrl
; is held. in: AL = FCP_CUT, BX = the pressed index. out: fcp_arm's CF;
; clobbers CX and DI, and through fm_armset AX, BX, DX and SI - fm_drag's
; kentc_di has them all, and it reads none of them after this
fm_dgarm:                       ; (DI is fm_drag's to lose: fm_dgwait has)
    mov di, [fm_vp]
    call fm_mods                ; (AL is FCP_CUT on the way in, always)
    test al, 4
    mov al, FCP_CUT
    jz .op
    dec ax                      ; FCP_COPY (filecp.inc pins the pair)
.op:
    xchg ax, bx                 ; AX = the index, BX the verb
    call fm_misin               ; ZF = 0: the press is on the set
    xchg ax, bx
    jnz fm_armset
    jmp short fm_c_clip.arm
%endif

fm_c_paste:                     ; File > Paste - into THIS window's folder
    call fm_vpdrv
    FS_CWD_LD bx, di
    jmp short fm_c_pasteto

fm_c_pastein:                   ; context menu > Paste Into - the folder the
                                ; pointer is on, not the one we are in: the
                                ; acting window's selection, if it is a folder,
                                ; AL = its drive and BX = its first cluster.
    call fm_sel_ok              ; Type 3 (the parent link, SPEC.md 19.5)
    jnc fm_c_pasteno            ; counts: pasting onto '..' pastes into the
                                ; folder above, which is what it looks like.
    call fmv_gdtype             ; (It was fm_selfold, kernel size pass 12: -4.)
    jb fm_c_pasteno             ; 0xFFFF, no selection, fails fm_sel_ok; CF = 1
    mov bx, [si+18]             ; from fmv_gdtype is not a folder: a no-op.
    LST_HI si                   ; ...and its high word (19.12.6)
    mov al, [di+FS_DRV]         ; It banked CX, SI and DI, which no caller
                                ; reads: fm_docmd reloads SI from
                                ; [fm_cmdwin] and its neighbours (fm_c_paste)
                                ; already leave DI and CX changed (kernel
                                ; size pass 17)
fm_c_pasteto:
    call fcp_paste              ; AL = FCPS_*; the operation may suspend on
    jmp fm_paste_res            ; an overwrite question (SPEC.md 22.3)
fm_c_pasteno:
    ret

fm_c_newwin:                    ; Nav > New Window - a second view of here
    mov di, [fm_vp]
    call fmv_here
    xor si, si                  ; same folder, so the same derived title
    jmp short fm_newwin

fm_c_opennew:                   ; Nav > Open in New Window - the selection
    call fm_sel_ok
    jnc fm_nw_none              ; 0xFFFF (no selection) also fails this
    call fmv_gdtype             ; SI -> the staged entry
    jne fm_nw_none              ; only a folder has somewhere to open INTO
    mov dx, [si+18]             ; its first cluster
    LST_HI si                   ; ...and its high word (19.12.6)
    call fm_stage_name          ; AX is still the index
    mov si, fm_name
    mov al, [di+FS_DRV]
fm_newwin:
    cmp word [fdlg_blk], 0      ; from inside a chooser it would land over
    jne fm_nw_full              ; a modal window nobody can then reach
    call fm_count               ; CX = windows already open
    cmp cx, FM_MAXWIN
    jae fm_nw_full
    call fm_seed                ; park the target for the new window's
                                ; fm_kinit, then let ui_task do the launch -
                                ; a DISK window's, which is the only launch
                                ; the deferred channel posts (inst_launch_post,
                                ; SPEC.md 29.4, written in here: it was a
                                ; far-entered .text thunk with this one
                                ; caller - -10 .text, +3 .cold). NOT
                                ; app_launch: it takes the lock we hold
    mov al, KIND_FILES + 1      ; (a command body may clobber anything)
    mov [inst_launch], al       ; one atomic byte store, so it is legal
                                ; under the gfx lock; ui_task's drain takes
    mov [ui_post], al           ; it as kind + 1, and the post SAYS SO once
                                ; (SPEC.md 13.13): nonzero is all it means,
                                ; files.inc's .package arm's own idiom
%if KIND_FILES + 1 == 0 || KIND_FILES + 1 > 255
  %error "fm_newwin posts kind + 1 through AL into [ui_post], which must not be 0"
%endif
fm_nw_none:                     ; we hold. The NEW window is what draws; this
    mov byte [fm_cmdchg], FMD_NONE  ; one is untouched, and so it is not
    ret                             ; redrawn (SPEC.md 22.13)
fm_nw_full:
    KDOOR snd_beep              ; at the cap app_launch would front an
    jmp short fm_nw_none        ; existing window and silently drop the seed,
                                ; which reads as "the menu did nothing". The
                                ; window is untouched either way, so the beep
                                ; joins the no-op above rather than carrying a
                                ; second copy of it

fm_c_nop equ fm_nw_none         ; the File and Disk menus' separators
                                ; (SPEC.md 22.12) - MENU_DIS, so nothing can select it, and
                                ; its body was fm_nw_none's to the byte. It is
                                ; only ever named by fm_jmp's dw table, which
                                ; an equ serves exactly as a label does


                                ; (Nav > Drive A: / Drive B: stand in front of
                                ; fm_mount now, which B: falls into)

fm_c_up:                        ; Nav > Up One Folder
    mov di, [fm_vp]
%ifdef OS88_FAT32
    mov ax, [di+FS_CWD]         ; (FS_CWD_TST through AX: a command's, and
    or ax, [di+FS_CWDH]         ; fmv_ishere writes it next - -4)
%else
    FS_CWD_TST di
%endif
    je .none                    ; already at the root: nothing is above it,
                                ; and saying so is not worth an error line
    call fmv_ishere             ; ONLY A WINDOW THE GLOBALS DO NOT DESCRIBE
    je .synced                  ; is synced (kernel hot-paths pass 1). Where
    call fmv_sync_x             ; they do, the sync's whole work is
.synced:                        ; dsk_chdir_q_x's media check - a boot-sector
                                ; read once the motor has stopped - and fm_go
                                ; below remounts through dsk_chdir, which
                                ; reads the boot sector again regardless: a
                                ; second isolated int 13h on every Up One
                                ; Folder (~250 ms on a 5150), whose answer
                                ; nothing here reads. The '..' below comes
                                ; out of the WINDOW'S OWN cache either way
    xor ax, ax                  ; SLOT 0 OF A SUBDIRECTORY'S LISTING IS THE
    call fmv_get_dir            ; PARENT LINK (SPEC.md 19.5), and dsk_up_open
    cmp word [si+16], 3         ; filled it for whichever volume kind this is:
    jne .none                   ; from '..' on a FAT disk, from [dsk_fsup] on
%ifdef OS88_FAT32               ; a REDIRECTED one, which has no sectors at
    mov ax, [si+14]             ; all. (The high word first, through AX:
    mov [dsk_ch], ax            ; LST_HI's, 19.12.6 - kern_mega size pass 3)
%endif
    mov ax, [si+18]
                                ; This used to call dsk_dotdot, which
                                ; reads a directory SECTOR - so Backspace and
                                ; Nav > Up One Folder were silently DEAD on
                                ; the RAM disk and the network volume, while
                                ; the '..' ROW right above them worked, that
                                ; being this same entry read the same way
                                ; (fm_open_sel, fdlg_dive). The type test is
                                ; what a missing link now looks like
%ifdef KERN_BIG
    lea bx, [di+FS_PATH]        ; DI is still [fm_vp]: fmv_ishere, fmv_sync_x
    call pth_pop                ; and fmv_get_dir keep it - and pth_pop keeps
                                ; AX, the cluster fm_go wants, so there is no
                                ; bank round it (kernel size pass 18, -6).
                                ; SI = the folder we arrive in, or 0
%else
    xor si, si                  ; the parent cannot be named without the
%endif                          ; grandparent's listing (SPEC.md 22)
.go:                            ; (fm_c_root's too: kernel size pass 21)
    jmp fm_go
.none equ fm_c_pasteno   ; its neighbour's ret (kernel size pass 16)

fm_c_root:                      ; Nav > Root Folder
    xor ax, ax
%ifdef OS88_FAT32
    mov [dsk_ch], ax            ; ...and its high word (SPEC.md 19.12.3)
%endif
    xor si, si
    jmp short fm_c_up.go

fm_vflip:                       ; the View button, V and the small build's
    mov di, [fm_vp]             ; header click: the OTHER view, back to the
    xor byte [di+FS_VIEW], 1    ; top. The context menu's as List / as Icons
                                ; were the two other ways in, and SPEC.md
                                ; 22.28 retired them (DI = [fm_vp] on the way
                                ; out, which fm_onkey_x's caller reads)
    and word [di+FS_SCRL], 0    ; row heights changed: the old first row is
    ret                         ; not this view's first row. `and`, not `mov`
                                ; (kernel size pass 18, -1): no caller reads
                                ; the flags - each repaints next
section .text                   ; DATA, so back to the kernel segment: cold code
                                ; reads it through DS (SPEC.md 2.6)


; =============================================================================
; The context menu (SPEC.md 12.4/22)
;
; A right-press in a file-manager window's content pops a menu at the
; pointer. This is not a convenience: under WF_FULL (SPEC.md 11.2) the ui
; ladder routes rows 0..19 to wm_hit and the bar is neither drawn nor
; clickable, so a FULLSCREEN file-manager window has no menu bar at all and
; the context menu plus the keyboard are its entire command surface. It is
; also why the in-window Refresh and view-toggle buttons stay: a one-button
; machine queues no EVT_RDOWN at all and must still be able to work.
;
; Three descriptors, chosen by what is under the pointer, all dispatching
; the same FMC_* ids the bar does through the same fm_jmp table - so no
; command gains a second implementation, and no command can drift into
; disagreeing with itself about which side of the gfx lock it is on.
; =============================================================================

MC_ITEMS    equ 0               ; word: array of near ptrs to NUL item strings
MC_CMDS     equ 2               ; word: parallel array of FMC_* bytes
MC_NITEM    equ 4               ; word: item count

; A descriptor is IMMUTABLE .text: four windows share these three, so nothing
; per-window (a selection, a disabled mask) may live in one. There is no
; disabled-item mask at all - a command with nothing to do (Up One Folder at
; the root, Rename with no disk) is the same silent no-op it already is from
; the bar, and one rule beats two.
;
; **The sharing is no longer the reason** (SPEC.md 47.3). ui_loc_gate points
; an item at a MENU_DIS twin on the press that OPENS the menu, when exactly
; one window is relevant, and the same trick works here - a shared descriptor
; only rules out per-window state that has to persist. What is left is a
; feature nobody has asked for rather than an impossibility, so if you are
; here to add it: it is doable, and the paragraph above is not an argument
; against it.
fm_ctx_file:                    ; the row under the pointer is a file
    dw fm_cxi_file, fm_cxc_file, 7 + FM_NUT
fm_ctx_fold:                    ; ...or a folder, which can also be opened
    dw fm_cxi_fold, fm_cxc_fold, 7
fm_ctx_dir:                     ; empty space: the folder's own commands
    dw fm_cxi_dir,  fm_cxc_dir,  5 + FM_NIMG / 3
fm_ctx_up:                      ; ...or '..' (SPEC.md 19.5), which opens and
    dw fm_cxi_fold, fm_cxc_fold, 2  ; opens-in-a-new-window like any folder
                                    ; and renames and deletes like nothing:
                                    ; the FIRST TWO of the folder's items,
                                    ; the same arrays cut short

; The compression pair is on THIS descriptor and on no other (SPEC.md 22.23),
; and that is a requirement rather than a nicety: under WF_FULL (SPEC.md 11.2)
; a file-manager window has no menu bar at all, so a right-press is the only
; surface either verb has there. A folder cannot be compressed and neither can
; '..', so the other three descriptors are unchanged.
fm_cxi_file:
    dw fm_s_open, fm_s_cut, fm_s_copy, fm_s_rename, fm_s_delete
    dw fm_s_compress, fm_s_uncomp
%ifdef KERN_BIG
fm_cxi_uto:
    dw fm_s_uncto               ; SPEC.md 22.23.6: the WF_FULL surface too -
%endif                          ; or its MENU_DIS twin (fm_rclick)
fm_cxc_file:
    db FMC_OPEN, FMC_CUT, FMC_COPY, FMC_RENAME, FMC_DELETE
    db FMC_COMPRESS, FMC_UNCOMP
%ifdef KERN_BIG
    db FMC_UNCTO
%endif

; Paste is on the FOLDER menu as well as the empty-space one, because
; "paste into that folder" is the thing a right-click on a folder is for -
; and it is the pointer-driven twin of the drag (SPEC.md 22.4). Cut and Copy
; come first so the two lists read the same way down to the divergence.
fm_cxi_fold:
    dw fm_s_open, fm_s_opennew, fm_s_cut, fm_s_copy
    dw fm_s_pastin, fm_s_rename, fm_s_delete
fm_cxc_fold:
    db FMC_OPEN, FMC_OPENNEW, FMC_CUT, FMC_COPY
    db FMC_PASTEIN, FMC_RENAME, FMC_DELETE

; SPEC.md 22.28 cut it from nine to four: Root Folder and the two drives are
; Nav's and their keys', and the view is the header button's and V's. What is
; left is two groups under a rule - what you SEE, then what you DO here - and
; the harmless pair goes first: the popup opens with its frame row under the
; pointer, so a release that slips one pixel lands on the first item, and
; Refresh is a cost of nothing where Paste writes files.
fm_cxi_dir:
    dw fm_s_refr, fm_s_up, fm_s_fsep, fm_s_paste, fm_s_mkdir
%ifdef OS88_IMG
    dw fm_s_mount               ; SPEC.md 18.101.5
%endif
fm_cxc_dir:
    db FMC_REFRESH, FMC_UP, FMC_FSEP, FMC_PASTE, FMC_MKDIR
%ifdef OS88_IMG
    db FMC_MOUNT
%endif
section .cold                   ; ...and back to cold code


; -----------------------------------------------------------------------------
; fm_rclick - select what the right-press is about, then run the popup
; in:  CX = x, DX = y (absolute), SI = window ptr; gfx lock HELD, UI task
; out: CF = 0 and a command latched in [fm_rcmdid]; CF = 1 nothing chosen
; clobbers: nothing else (flags aside)
;
; Split from fm_rcmd for one reason: only the command is billed. The time a
; user spends holding the button is nobody's CPU cost, and charging the
; tracking loop to the instance would let one long press dominate its Task
; Manager row - which is exactly why menu_track is unbilled too (SPEC 13).
;
; FS_SEL moves so the row the menu is about is visibly the row under the
; pointer. FS_CLKT does NOT: it is the double-click detector's other half,
; and stamping it here would make a right-click followed within FM_DBLCLK
; ticks by a left click on the same row read as a double-click and launch a
; package the user never opened (SPEC.md 13).
; -----------------------------------------------------------------------------
fm_rclick_x:
    call kentc_di               ; KENT: push ax..di






    mov [fm_cmdwin], si         ; fm_rcmd acts on this window; fm_docmd's
    call fm_click_in            ; repaint needs it too. Was an editor line
                                ; up in THIS window? Banked BEFORE ending one,
                                ; exactly as fm_onclick does - the two
                                ; selection bands below cannot put a
                                ; rewritten status line back, and the flag is
                                ; per-CLICK, so a stale one from the last
                                ; left-click is not an answer. A right-click
                                ; abandons a half-typed name exactly as a left
                                ; one does (SPEC.md 22)

    push cx                     ; the popup anchors on the ABSOLUTE press
    push dx                     ; point; everything between here and the pop
                                ; works in content coordinates

    call fm_relayout_si         ; the same content-relative transform
                                ; fm_onclick makes, publishing the mirrors
                                ; fm_hit reads

%ifdef FM_MSEL
    call fm_manyvp              ; a SET is kept whatever the press is on,
                                ; and the menu is an entry's, acting on the
    mov di, fm_ctx_file         ; set (SPEC.md 22.27)
    jnz .have
%endif
    call fm_hit                 ; AX = directory index, CF = 1 = not a row
    mov di, [fm_vp]
%ifdef FM_MSEL
    call fm_mone                ; the row under the pointer, selected - drawn
                                ; here, as the diff from whatever the
    inc ax                      ; selection was (SPEC.md 22.27)
    jz .empty
    dec ax                      ; (fmv_gdtype takes the index in AX)
%else
    jc .empty

    mov [di+FS_SEL], ax         ; the row under the pointer, selected
%endif
    mov di, fm_ctx_file
    call fmv_gdtype             ; SI -> the staged entry (SPEC.md 19)
    jb .have
    mov di, fm_ctx_fold         ; a folder has somewhere to open INTO...
    je .have
    mov di, fm_ctx_up           ; ...and the parent link has only that
    jmp short .have             ; (SPEC.md 19.5: this fell into .empty from
                                ; 52d31a2 on, which stored the 0xFFFF meant
                                ; for FS_SEL over fm_ctx_up's own first word
                                ; and then showed '..' the background menu -
                                ; found in kernel size pass 9)
.empty:
%ifndef FM_MSEL
    or word [di+FS_SEL], -1     ; (flags dead: the cmp below)
%endif
    mov di, fm_ctx_dir
.have:
    push di                     ; fm_sel_bar preserves everything, but the
                                ; fm_repaint fallback below is the 400-line
                                ; painter and uses every register there is
    mov si, [fm_cmdwin]
    cmp byte [fm_wased], 0      ; an editor line was up: fm_edit_end rewrote
%ifdef FM_MSEL                  ; the status line, so the whole window owes
    je .rc_shown                ; (the bands are drawn already, above - in
%else                           ; that one case the repaint follows them)
    jne .rc_full
    call fm_lsel_bar            ; SPEC.md 22.2, exactly as fm_onclick does it:
                                ; the old band off...
    mov di, [fm_vp]
    mov ax, [di+FS_SEL]
    mov [fm_lsel], ax           ; keep fm_layout's mirror honest
    call fm_sel_bar             ; ...and the new one on. The selection is the
    jmp short .rc_shown         ; ONLY thing a right-click changes, and this
%endif
.rc_full:                       ; still puts it on screen BEFORE the popup, so
    call fm_repaint             ; the save-under captures the new highlight
.rc_shown:
%ifdef KERN_BIG
    mov ax, fm_s_uncto          ; Uncompress To... opens a Save box, so inside
    cmp word [fdlg_win], 0      ; the chooser - the one Disk window a press
    je .uto                     ; can reach while one is up - it is GREY, a
    dec ax                      ; fact (SPEC.md 47, 38.1): its MENU_DIS twin
.uto:
    mov [fm_cxi_uto], ax
%endif
    pop di
    pop dx                      ; the absolute press point again
    pop cx

    mov bx, [di+MC_ITEMS]
    mov ax, [di+MC_NITEM]
    KDOOR menu_popup              ; CF = 1 nothing chosen; CF = 0 and AL = the
    jc .out                     ; item index (DI, the descriptor, survives)

    mov bx, [di+MC_CMDS]        ; AL is bounded by MC_NITEM (menu_hover), so
    xlatb                       ; the parallel command array is in range
    mov [fm_rcmdid], al         ; (xlatb, kernel size pass 20: the index is
    clc                         ; unsigned and AX is the ladder's to restore)
.out:
    jmp kretfc_di

; =============================================================================
; The status-line name editor (SPEC.md 22)
; =============================================================================

; -----------------------------------------------------------------------------
; fm_editkey - one keystroke while the front window's FS_EDIT is armed
; in:  AL = ascii, AH = scan; gfx lock held, [fm_vp] published. AL is non-zero
;      for every mode but 3, whose one affirmative key carries no ASCII at all
;      - fm_onkey_x passes THAT scan code through and swallows all the others,
;      so no other mode here can be answered by a key with no character in it
; out: nothing (all registers preserved)
;
; In the two NAMING modes characters are filtered through diskw.inc's OWN
; dskw_char - the same routine dskw_name83 will apply at commit time - so the
; line shows exactly the bytes that will be stored and a name can never look
; accepted and then come back FERR_NAME.
;
; The DELETE confirmation (mode 3) is not a line editor at all and is handled
; first: the DELETE key says yes and EVERY other key says no. That asymmetry
; is the point (SPEC.md 22). There is no undo and no trash on this system, so
; the mode accepts exactly one affirmative keystroke - a stray character can
; never leave a delete armed, waiting for a key the user meant for something
; else entirely. Enter is not that key BECAUSE it is every other mode's, and
; opens the selection in the resting window: it is the keystroke most likely
; to be pressed from habit or to be sitting in the BIOS buffer already, which
; is the exact thing this mode exists to be immune to.
; -----------------------------------------------------------------------------
fm_editkey:
    call kentc_di
    mov di, [fm_vp]
    mov bl, [di+FS_EDIT]        ; the mode, once: BX is free until the text
    xor bh, bh                  ; arm loads the length into it. Modes 3 to 7
    sub bx, 3                   ; are a COUNT-DOWN, a `dec` each: BH = 0, so
    je .confirm                 ; modes 0-2 borrow to 0FFFxh and mode 8 is 5,
    dec bx                      ; and neither can reach zero in four steps
    je .replace
    dec bx
    je .confirmf                ; Format (SPEC.md 22.12) takes mode 3's
                                ; asymmetry unchanged, and wants it more:
                                ; there is no undo, and the operation is not
                                ; one file but every one of them
    dec bx
    je short .swap              ; the disk-swap prompt (SPEC.md 2.8.5)
    dec bx
    je .clone                   ; the cloner (SPEC.md 22.21.2), and the ONE
                                ; place in this file it is answered: four
                                ; prompts, one FS_EDIT value, and the step
                                ; lives in the cloner's own claim
    cmp al, 13
    je .commit
    cmp al, 27
    je .cancel
    jmp .text                   ; the name being typed: AFTER the exit, so
                                ; every mode's `je` above is short (size pass
                                ; 8)

    ; The replace question (SPEC.md 22.3). Three answers, and the default is
    ; the safe one for the same reason mode 3's is: Enter replaces THIS file,
    ; 'a' replaces every one that follows, and anything else stops the
    ; operation with what has already been copied left in place.
.replace:
    mov ah, 1                   ; Enter: replace THIS one. Enter is tested
    cmp al, 13                  ; FIRST and leaves AH = 1 untouched - a
    je .rep_go                  ; version that counted `inc ah` up from the
    and al, 0xDF                ; stop value jumped over that increment, so
    inc ah                      ; Enter delivered 0 and STOPPED the operation
    cmp al, 'A'                 ; under a line saying 'Enter=yes'. 'a' or
    je .rep_go                  ; 'A': all (2). Anything else: stop (0)
    xor ah, ah
.rep_go:
    mov al, ah
    call fcp_answer             ; AL = FCPS_* on the way back
    call fm_paste_res
    jmp .out                    ; NEAR: the clone's branch (SPEC.md 22.21.2)
                                ; sits between here and the tail now

    ; Format's confirmation takes ONE key the other two do not: Space offers
    ; the other format this DRIVE makes (SPEC.md 18.96.4) - 1.44M/720K on a
    ; 3.5" HD drive, 1.2M/360K on a 5.25" one, 720K/360K on an external
    ; unit. The probe named both and the read only picked which came first,
    ; so a swap can never reach a row the drive does not make.
    ;
    ; A drive with one format has no other, so Space FALLS THROUGH and still
    ; means no there: the line does not name the key in that case (47), and a
    ; key that is not advertised must not quietly change what it used to do.
.confirmf:
    cmp al, ' '
    jne .confirme               ; Enter, or no (kernel size pass 20: straight
    cmp byte [fm_fmtalt], 0xFF  ; to the Enter test, so .confirm is mode 3's
    je .confirme                ; alone). The SAME byte the line is composed
                                ; from, so the two cannot disagree
    mov cl, 8                   ; the row and fm_fmtalt, the byte after it -
    rol word [fm_fmtrow], cl    ; swapped as one word, in place (CX is the
                                ; entry's to restore, and .lineonly writes
                                ; the carry: kernel size pass 21, -2)
    jmp .lineonly               ; the size on the line IS [fm_fmtrow], so the
                                ; redraw is the one a typed rename character
                                ; already takes - nothing else on the window
                                ; moved
    ; The clone (SPEC.md 22.21.2). THE TRANSFER HAPPENS INSIDE clo_call:
    ; Enter on the source prompt IS the read pass and Enter on the target
    ; prompt IS the identity check and the write pass, so a keystroke here can
    ; be a minute of frozen machine with SPEC.md 12.8's bar on it. That is the
    ; same side of the gfx lock every other file operation in this module is
    ; already on, and the same one Format's own Enter is on.
    ;
    ; CLA_LINE is `.lineonly` - CF = 0, "the prompt changed and the window did
    ; not" - for a keystroke that may have just moved 360KB, and it is right
    ; for Format's Space's reason: the LISTING did not move.
.clone:
    mov dl, CLV_KEY
    call clo_call               ; AL = CLA_*, AH = CERR_*, BL/BH = the volumes
    jc .clonebad                ; ...unless CF=1, which is AX = CERR_* in the
                                ; OTHER alphabet (SPEC.md 18.99.7): DISKOPS.DRV
                                ; could not be re-read, which is an error and
%ifdef KERN_BIG
    cmp al, CLA_JDONE           ; Uncompress To's join ended (SPEC.md 22.23.6):
    je .joindone                ; it has said its verdict and freed its claim
%endif
    cmp al, CLA_LINE            ; not an answer
    jne .clone_end
    jmp .lineonly               ; NEAR: three prompts' worth of code sits
                                ; between here and it
%ifdef KERN_BIG
.joindone:
    call fm_edit_end            ; mode 7's end: CLV_FREE finds no claim, and
    call fmv_bcast              ; the image is dropped - then the target's
    jmp .out                    ; windows re-list and this one repaints
%endif
.clonebad:
    mov ah, al                  ; AL was a CERR_*, so it is said as one
    mov al, CLA_ERR
.clone_end:
    call fm_clone_res           ; the verdict, the re-home and the re-list -
    jmp .out                    ; and fm_edit_end inside it is what frees the
                                ; claim and drops the image (SPEC.md 2.8.3)

.confirm:                       ; mode 3, the DELETE confirmation: the Delete
    cmp ax, 0x5300              ; key says yes and EVERY other key - Enter
    SKIPCX2                     ; included - says no (SPEC.md 22). The whole
                                ; word again: AL = 0 is what keeps a NumLock
                                ; '.' out. SKIPCX2 steps over the Enter test
                                ; with ZF kept (CX is dead: every way out is
                                ; fm_edit_commit, fm_edit_end or the ladder)
.confirme:                      ; the FORMAT confirmation takes ENTER (SPEC.md
    cmp al, 13                  ; 22.12): what it borrows from format was
    jne .cancel                 ; asked for by neither Delete nor any other
.commit:                        ; key, so there is no gesture to complete -
    call fm_edit_commit         ; and anything but Enter means no
    jmp short .out
.cancel:
    ; The FORMAT prompt is TWO lines (SPEC.md 22.12), so one status line
    ; cannot undo it: .lineonly is CF = 0, "the status line is all that
    ; moved", and fm_status_only repaints exactly that. Escape therefore left
    ; `Format B: as 360K?` on the row ABOVE it for ever - reported off the
    ; field as the prompt not clearing AND as corruption over it, which are
    ; the same line nobody erased (docs/FIELD-NOTES.md 17.1).
    ;
    ; Right for every OTHER mode, which is why it survived: 1, 2 and 3 are
    ; one-line prompts, and mode 4's two-line replace question never reaches
    ; here - it is answered at .replace. And it never showed on the Enter
    ; path, because the format's own fmv_load repaints the whole window,
    ; which is exactly how every test in this tree missed it.
    ;
    ; ...and mode 7 is not tested here at all, deliberately: clo_call answers
    ; Esc itself (SPEC.md 22.21.2), so the clone's prompts never reach this.
    mov al, [di+FS_EDIT]        ; read BEFORE fm_edit_end clears it, which
    call fm_edit_end            ; keeps every register (its ladder)
    sub al, 5                   ; ONE range test, and its CARRY is the answer:
    cmp al, 6 - 5 + 1           ; CF = 1 for 5 and 6, the two-line prompts -
    jmp short .pops             ; the swap prompt is two lines too - so the
                                ; window is owed; CF = 0 for the rest, whose
                                ; one line is all that moved (kernel size
                                ; pass 20: the two arms and their two
                                ; fm_edit_end calls were one)
.lineonly:                      ; CF = 0: the typed name is ON the status line
    CLC_OR_STC .out             ; and NOTHING else on this window moved, so a
.pops:                          ; keystroke owes one line, not a repaint. .out:
    jmp kretc_di                ; anything else - commit, cancel, the replace
                                ; question - changed the listing or the mode
                                ; and still owes the whole window. `pop` does
                                ; not touch flags, so CF survives to the caller

    ; Mode 6's answers, AFTER the exit (size pass 8): the ladder's other
    ; targets are then nearer
.swap:
    ; Enter advances a step and anything else abandons the whole operation -
    ; mode 5's asymmetry, for mode 5's reason. Step 0 asks for the system disk
    ; and step 1 asks for the disk to be formatted, so the SECOND Enter is the
    ; one that reaches the probe.
    cmp al, 13
    jne .cancel                 ; two lines: .cancel answers CF = 1
    cmp byte [fm_fmtstep], 0
    jne .swapgo
    mov al, MOD_FMT             ; ...or the CLONER's, which is the whole of
    add al, [fm_swapwho]        ; what SPEC.md 22.21.4 costs this prompt: one
%if MOD_DISKOPS - MOD_FMT != 1  ; byte (0 the formatter, 1 the cloner - so
  %error "fm_editkey's .swap picks the module as MOD_FMT + [fm_swapwho]"
%endif                          ; one add, kernel size pass 20), rather than
                                ; a second mode every ladder in this file
                                ; would have to learn about
    call mod_need               ; the system disk is in NOW - or it is not
    jc .swapno                  ; (both arms load AL afresh)
    inc byte [fm_fmtstep]       ; 0 to 1, as .swapgo's test just said it was
                                ; 0. FORMATTER AND CLONER ALIKE: re-arm the same
    mov al, 6                   ; mode at step 1, only the line changes. The
    call fm_edit_arm            ; cloner asks for its OWN disks itself, so it
                                ; has no second step - and it wants step 1 for
                                ; the formatter's reason anyway, the disk in
                                ; the drive being the SYSTEM disk now
                                ; (SPEC.md 22.21.4). These were two arms of a
                                ; `cmp byte [fm_swapwho], 0` whose sides were
                                ; identical to the byte
    jmp .out
.swapno:                        ; it still could not be read: say which disk
    mov si, fm_s_swapno         ; and leave the window as it was (SPEC.md 59).
    call fm_toast_si            ; SI is kretc_di's; toast_show keeps every
    jmp short .cancel           ; register, DI included, and FS_EDIT is
                                ; still 6, so .cancel answers the two lines
.swapgo:
    call fm_edit_end            ; the prompt is spent; each of these arms its
    cmp byte [fm_swapwho], 0    ; own prompt, or toasts what it could not read
    jne .swapgoc
    call fm_fmt_go
    jmp .out
.swapgoc:
    call fm_clone_go
    jmp .out

.text:
    mov bl, [fm_elen]           ; BX = the length, for every arm below
    xor bh, bh
    cmp al, 8
    je .back
    cmp bl, 12
    jae .nochg                  ; 8 + '.' + 3 is the whole 8.3 budget
    cmp al, '.'
    jne .ordinary
    or bl, bl
    jz .nochg                   ; a short name may not start with the dot
    call fm_hasdot
    jnc .store                  ; ...and may not carry a second one
.nochg:                         ; A REFUSED CHARACTER MOVED NOTHING, so it owes
    jmp .lineonly               ; what an accepted one owes and no more - the
                                ; prompt already says what it says. These four
                                ; sites answered .out, "the caller owes the
                                ; whole window", which was harmless only for
                                ; as long as nothing read that answer (SPEC.md
                                ; 22.13.3): reconnecting the branch without
                                ; this would repaint the window every time a
                                ; rename prompt was typed a comma
.ordinary:
    call dskw_char_x            ; upper-cases, or CF=1 = not in the FAT set
    jc .nochg
.store:
    mov [fm_ebuf+bx], al
    inc bx                      ; the new length, and the NUL goes after it -
    inc bx                      ; plus one for .back's `dec`, which this falls
                                ; into (kernel size pass 20: BX is at least 2
                                ; there, so its `js` is never taken)
.back:
    dec bx                      ; BH is 0, so BX is the NEW length - and -1
    js .nochg                   ; when it was 0: a BACKSPACE THAT REMOVED
                                ; NOTHING owes the same as a refused
                                ; character, the prompt being already empty.
                                ; `.out` answers CF=1, which fm_onkey_x reads
                                ; as "repaint the whole window" - so holding
                                ; Backspace on an empty Rename or New Folder
                                ; box repainted the listing at every typematic
                                ; repeat. The terminator lands on the
.term:                          ; character just dropped - the -1 that used
    mov [fm_elen], bl           ; to be here punched a NUL one byte EARLIER,
    mov byte [fm_ebuf+bx], 0    ; so the name displayed short and every
    jmp short .nochg            ; character typed after a backspace landed
                                ; behind that NUL and never appeared


; -----------------------------------------------------------------------------
; fm_hasdot - does the name being typed already carry a '.'? (internal)
; in:  nothing
; out: CF=1 if it does; clobbers SI. Both callers reload SI after it
;      (fm_editkey's .text leaves through the ladder, fm_extkeep's own SI is
;      a declared clobber) - so it is not banked (kernel size pass 17)
; -----------------------------------------------------------------------------
fm_hasdot:
    mov si, fm_ebuf             ; lodsb wants DF=0 (SPEC.md 1). It had a
    push ax                     ; second entry, fm_dotin, for the Standard
                                ; File dialog's own name box - which is this
                                ; editor now (SPEC.md 38.5)
.s:
    lodsb
    or al, al
    jz .o                       ; CF = 0: `or` clears it
    cmp al, '.'
    jne .s
    stc
.o:
    pop ax
    ret

; -----------------------------------------------------------------------------
; fm_edit_commit - Enter in the editor: do whatever was armed (SPEC.md 22)
; in:  [fm_vp] published; gfx lock held, UI task - dskw_*'s required context
; out: nothing; the verdict is said as a toast
; clobbers: AX..DI, flags (its one caller, fm_editkey, banks them)
;
; Every dskw_* resolves its name in [dsk_cwd], which is whichever window last
; navigated - so the sync is not a nicety: without it a New Folder typed in
; a background window would be created in another window's directory, and the
; only evidence would be that it never appeared in the listing. Read that
; sentence again with "deleted from" in place of "created in" and it is
; obvious why Delete needs it more than the other two do.
;
; Every dskw_* remounts on success with [dsk_cwd] preserved (SPEC.md 18.4),
; so the globals are already right afterwards and fmv_bcast is a pure memory
; copy into every window on this folder - ours first, because our own cache
; is a listing taken before the write, and it is fmv_bcast that clears the
; FS_SEL indices that pointed into it.
;
; Rename and Delete work from fm_onam, the name captured when the mode was
; armed, NOT from FS_SEL now: an 8.3 display name is a legal dskw_name83
; input (SPEC.md 19), and it cannot go stale under us the way an index can.
; -----------------------------------------------------------------------------
fm_edit_commit:                 ; (no frame: fm_editkey, its one caller, banks
                                ; AX..DI round it - kernel size pass 15)
    mov di, [fm_vp]
    mov al, [di+FS_EDIT]
    cmp al, FM_ESAVE            ; the Save chooser's box: its own answer,
    je .save                    ; empty included (SPEC.md 38.5)
    cmp al, 5
    je .fmt
    cmp al, 3
    je .del
    cmp byte [fm_elen], 0
    je .jdone                   ; nothing typed: Enter simply cancels
    call fmv_sync_x             ; act in OUR folder (SPEC.md 22.1)
    cmp al, 2
    je .ren
    mov si, fm_ebuf
    call dskw_mkdir_x           ; CF=1 with AX = FERR_* (SPEC.md 18.5)
    jmp short .verdict          ; (short since Format moved past the exit)
.ren:
    call fm_extkeep             ; typed no extension? keep the old one (22.10)
    ; ...and a name that came back UNCHANGED is Enter on an untouched
    ; prompt, which used to be the empty buffer above and cancelled. Seeding
    ; the buffer took that exit away - the buffer is never empty now - and
    ; Enter on an untouched prompt would otherwise ask to rename a file to
    ; the name it has, which dskw_rename answers with 'Name taken': a refusal
    ; where it was a no-op. Uppercase-exact: both sides are 19.1 display
    ; names, sanitized alike (SPEC.md 22.10). It was fm_samename jumping into
    ; dsk_streq, written here at their one call (kernel size pass 14): AX is
    ; spent by the rename below and SI and DI are reloaded for it, so the
    ; compare banks nothing
    mov si, fm_ebuf
    mov di, fm_onam
.samec:
    lodsb                       ; (kernel size pass 18, -2: lodsb for the
    cmp al, [di]                ; load and its `inc si`, and the loop closed
    jne .renew                  ; they differ: rename
    inc di                      ; by its own `jnz` - .renew reloads SI and DI)
    or al, al
    jnz .samec
    jmp short .done             ; equal to the NUL: nothing to do
.renew:
    mov si, fm_onam             ; old name...
    mov di, fm_ebuf             ; ...new name; the eleven name bytes and
    call dskw_rename_x          ; nothing else move (SPEC.md 18.4)
    jmp short .verdict
.del:
    call fmv_sync_x             ; (which keeps a multi-selection's bits)
%ifdef FM_MSEL
    mov bx, fm_mw_del           ; the walk's callee, and the one entry's body
    call fm_many                ; a SET (SPEC.md 22.27), by name out of this
    jz .del1                    ; window's listing. The bits cannot have
                                ; changed since the arm: the line swallows
    call fm_mwalk               ; every key and any click ends it. CF = 1
    jnc .bcast                  ; with AX = FERR_* at the first failure,
    call fm_sayerr              ; which is said - and what WAS deleted is
    jmp short .bcast            ; broadcast either way. No write batch: a
.del1:                          ; delete finds its name on the DISK, and
                                ; each one's sync only marks and owes
    call bx                     ; ...and one entry is the walk's own body
%else
    mov si, fm_onam
    cmp byte [fm_odir], 0
    je .delfile
    call dskw_rmtree            ; a folder AND everything under it (18.6) -
                                ; the confirmation line says so, and there is
                                ; no undo on this system, which is exactly
                                ; why it is a confirmation and not a click
    jmp short .verdict
.delfile:
    call dskw_delete_x
%endif
.verdict:
    jc .bad
.bcast:
    call fmv_bcast              ; the new listing reaches every window that
.jdone:
    jmp short .done             ; is showing this folder
.bad:
    call fm_sayerr              ; every failure gets visible text (22) - as a
                                ; TOAST now (SPEC.md 59.5): a verdict is a
                                ; report about what just happened, not a fact
                                ; about this window, so it wants no per-window
                                ; byte, no status-line rung, and no later
                                ; interaction to come along and retire it.
                                ; fm_sayerr banks BX/CX, because this routine
                                ; promises to preserve every register and
                                ; saves only AX, SI and DI
    jmp short .done
.save:
    mov al, FDH_COMMIT          ; posted, not acted on: the chooser is the
    call fdlg_hook              ; window this key is about to draw (38.6)
.done:
    jmp fm_edit_end             ; ...whose frame and `ret` are ours too

    ; FORMAT IS PAST THE EXIT (kernel size pass 11): in line it put the Save
    ; box's `je .save` out of a short jump's reach.
    ;
    ; Format (SPEC.md 22.12). The row is the one the PROMPT was built from,
    ; not one re-derived now, for the reason Rename and Delete work from
    ; fm_onam rather than from FS_SEL: what the line asked about has to be
    ; what happens.
    ;
    ; No fmv_sync here and none wanted - fm_c_format did it when it armed the
    ; mode, the volume cannot have moved since (the UI task has been inside
    ; this window's keystrokes throughout), and a sync now would cost a
    ; doomed mount of the very disk we are about to replace.
.fmt:
    call dskw_format            ; [fm_fmtrow] - and PROVED: the size may have
                                ; been the USER's, and a 720K volume a
                                ; 40-cylinder drive cannot hold mounts
                                ; perfectly and then lies (18.96.2), so the
                                ; image reads its last sector back and falls a
                                ; 720K back to 360K. BEFORE the re-list below,
                                ; because that makes the disk a second time and
                                ; the window has to describe the platter
    jc .bad
    push ax                     ; AL = did it fall back? Banked across the
                                ; re-list, because the verdict below is one
                                ; message or the other and never both
    call fm_vpdrv               ; the volume is a different one now, so the
                                ; window is re-listed at its ROOT rather than
    call fm_fmt_home            ; at the folder it was pretending to be in -
                                ; and so is every SIBLING window on this drive,
                                ; which is only reachable since a mountable
                                ; volume became formattable (17.2)
    xor dx, dx
    call fmv_load
    push si
    call fm_settitle0           ; ...and the caption follows it: 'Disk' is
                                ; the one name fm_settitle can always derive
    pop si

    ; 'Formatted B:' in the menu bar (SPEC.md 22.12.1). SPEC.md 59.6's
    ; reasoning where it is strongest: a format is seconds of floppy the user
    ; waited for, so the success is worth saying and not only the failure -
    ; and the window behind it is no substitute, because 'Drive B: 0 files'
    ; is a fact about the volume rather than a report of what just happened.
    ;
    ; INLINE, and only because it has one call site: fm_edit_commit has
    ; already saved AX, SI and DI, so a proc here would spend ten bytes of
    ; `.cold` re-saving them - and the cold rung had 51 bytes in it.
    ;
    ; It is said AFTER fmv_load, not before. That was FORCED until SPEC.md
    ; 59.8: a mount arms SPEC.md 12.8's file-activity widget, which shared
    ; the strip's pixels and which toast_show refused while it was up. The
    ; refusal is gone and the two are laid out apart (SPEC.md 59.9.2), so
    ; this is just the tidier order now - the verdict after the work.
    pop ax                      ; ...the banked verdict
    or al, al
    mov ah, [di+FS_DRV]         ; the WINDOW's drive, which is what the image
    mov di, fm_hdrbuf           ; letters (SPEC.md 2.8.6) - borrowed, because
                                ; toast_show COPIES into toast_buf and the
                                ; painter stages this afresh later
    mov al, 2                   ; 'Formatted B:'...
    jz .fmtsay
    mov al, 4                   ; ...or 'Made 360K, not 720K' (SPEC.md 18.96.2)
.fmtsay:
    call dskw_fmt_line          ; and THIS is before .done's fm_edit_end, so
                                ; the image is still loaded
    call fm_toast_hdr
    jmp short .bcast


FM_DRAGMIN  equ 4               ; pixels the pointer must leave the press
                                ; point by before a click becomes a drag
%ifdef FM_MSEL
FM_NAMEX    equ 120             ; a LIST row is an entry left of this, and
                                ; background for starting a drag select right
                                ; of it (SPEC.md 22.27): a name is at most 12
                                ; characters at x = 24, so it ends by 120
%endif

; -----------------------------------------------------------------------------
; fm_drag - drag an entry onto a folder, which MOVES it (SPEC.md 22.4)
; in:  CX = press x, DX = press y (absolute), SI = the window, AX = the
;      directory index under the press; the gfx lock is HELD (this runs
;      inside W_ONCLICK)
; out: CF=0 = it was a drag and the drop is handled - the caller must not
;      also treat the press as a click; CF=1 = the pointer never left the
;      row, so it was an ordinary click and nothing was drawn. Every other
;      register preserved (kentc_di/kretc_di): fm_onclick_x relies on AX and
;      BX coming back
;
; ui_drag's loop, with three differences. The lock is already held, so this
; never calls gfx_lock - it unlocks and re-locks around the yield exactly as
; ui_drag's tracking pass does, and returns holding it. The outline is a row,
; not a window. And the drop target is resolved against EVERY visible window
; rather than the one we started in, which is the whole point: a drag from a
; GAMES window onto a folder in an APPS window is the same move Cut and
; Paste would have made (SPEC.md 22.3).
;
; A drag is a MOVE, always - the Macintosh rule for a drag within one
; volume, and the one this system can honour without a modifier key it has
; no way to report (int 16h shift state is not sampled anywhere else here).
; It TAKES THE CLIPBOARD to do it, arming a Cut the moment the pointer leaves
; the row: a drag is the same operation as Cut-then-Paste (SPEC.md 22.3) and
; giving it a second transport would be a second thing to keep correct.
; -----------------------------------------------------------------------------
fm_drag:
    call kentc_di
    mov [fm_dgidx], ax
    mov [fm_dgwin], si
    call fm_dgwait              ; the WAIT is a routine, press, mouse test and
    jc .out                     ; all - on kern_big the desktop's items move
                                ; by the same four pixels (SPEC.md 26.9), and
                                ; kern_small's copy of it inline was the same
                                ; loop over two words of .bss (size pass 10)
.begin:
    mov bx, [fm_dgidx]          ; the drag IS a Cut, armed here rather than
    mov al, FCP_CUT             ; at the press, so an ordinary click never
%ifdef FM_MSEL
    call fm_dgarm               ; ...or the whole SET, or a Copy (22.27)
%else
    call fcp_arm                ; disturbs a clipboard the user filled
%endif
    jc .out                     ; '..' (SPEC.md 19.5) is not draggable
    call fm_dgmove
    call fm_dgxor               ; the outline is up from here on
.track:
    mov di, ui_ev
    KDOOR evq_mup               ; the discard owes the wake bookkeeping
    jnc .drop                   ; (74.1.1), exactly as fm_dgwait's
.nomup:
    test byte [mouse_btn], 1    ; the fallback ui_drag documents: a dropped
    jz .drop                    ; EVT_MUP still ends the drag by level
    call fm_dgxor               ; erase at the OLD position...
    call ct_cw_gfx_unlock         ; ...only then may the lock drop
    call KERNEL_SEG:cw_task_yield
    call ct_cw_gfx_lock
    call fm_dgmove              ; ...take the new one...
    call fm_dgxor               ; ...and draw there
    call fm_linger
    jmp short .track

.drop:
    call fm_dgxor               ; erase; the lock stays held to the end
    call fm_dgdrop
    clc
.out:                           ; (the two refusals above arrive with CF = 1
    jmp kretc_di                ; and come straight here - pass 15)

; -----------------------------------------------------------------------------
; fm_dgwait - fm_drag's wait, shared with the desktop's items (SPEC.md
;             26.9): has the pointer left the press point by FM_DRAGMIN?
; in:  CX, DX = the press, held in the registers for the whole wait - every
;      call in it keeps them (register discipline, SPEC.md 1); the gfx lock
;      HELD
; out: CF = 0 it has, with the button still down; CF = 1 the button came up
;      first - an ordinary click - or there is no mouse at all. The lock is
;      held again either way
; clobbers: AX, DI, flags - both callers have them banked
;
; NO MOUSE, NO DRAG: the keyboard's button is latched for the whole dispatch
; of the press and the pointer cannot move until that returns, so the wait
; could only ever end on a SECOND press - an ordinary click would cost two and
; a double-click four. Drag and drop wants a mouse, exactly as it did before
; the keyboard mouse existed (fm_drag's note).
; -----------------------------------------------------------------------------
fm_dgwait:
    cmp byte [mou_ptr], 0
    je .click
.wait:
    mov di, ui_ev
    KDOOR evq_mup               ; the discard owes the wake bookkeeping
    jnc .click                  ; (74.1.1), exactly as fm_drag's .track's
    test byte [mouse_btn], 1
    jz .click                   ; released without moving: a click
    mov ax, [mouse_x]
    sub ax, cx
    call fm_dgabs
    jae .drag
    mov ax, [mouse_y]
    sub ax, dx
    call fm_dgabs
    jae .drag
    call ct_cw_gfx_unlock       ; the tick waited out with the lock FREE:
    call fm_linger              ; nothing is drawn, so the cursor may move
    call ct_cw_gfx_lock         ; (SPEC.md 7.1.3) - which every gfx_unlock/
    jmp short .wait             ; gfx_lock round trip in an UNPACED loop
                                ; would spend as a cursor erase and redraw,
                                ; ~1.9 ms of the field machine each
.click:
    stc
    ret
.drag:                          ; both `jae`s arrive with CF = 0 (kernel size
    ret                         ; pass 15: the clc went)

; fm_linger - yield until the tick turns over (fm_dgwait's wait, and the
; drag outline's between two moves). Clobbers AX.
fm_linger:
    mov ax, [ticks]
.l:
    call KERNEL_SEG:cw_task_yield
    cmp ax, [ticks]
    je .l
    ret

; -----------------------------------------------------------------------------
; fm_dgabs - |AX| against FM_DRAGMIN (module-internal): out AX = |AX| and CF
; = 0 when it is that far - the flags of `cmp ax, FM_DRAGMIN`, which both of
; fm_dgwait's axes asked next
; -----------------------------------------------------------------------------
fm_dgabs:
    or ax, ax
    jns .out
    neg ax
.out:
    cmp ax, FM_DRAGMIN
    ret

; -----------------------------------------------------------------------------
; fm_dgmove - take the pointer's position as the outline's next one
; out: nothing; clobbers AX. Its three calls (fm_drag twice, desksc.inc's
;      sc_m_move through wm_cbd) each read AX next only after loading it -
;      AX was banked here for none of them (kernel size pass 17)
; -----------------------------------------------------------------------------
fm_dgmove:
    mov ax, [mouse_x]
    sub ax, 8
    mov [fm_dgx], ax
    mov ax, [mouse_y]
    sub ax, 4
    mov [fm_dgy], ax
    ret

; -----------------------------------------------------------------------------
; fm_dgxor - the drag outline, at [fm_dgx]/[fm_dgy]
; out: nothing (all registers preserved)
; fm_dgmove is what advances those two, and the pairing is binding: the
; erase must use the coordinates the draw used or it leaves a rectangle
; behind and paints a second one.
; VRAM-direct for ui_drag_xor's reason (SPEC.md 32): a transient overlay
; XOR-erased before the lock ever drops.
; -----------------------------------------------------------------------------
fm_dgxor:
    call kentc_bp               ; (BP too: the outline goes through
    mov ax, [fm_dgx]            ; the position it was DRAWN at, not where the
    mov bx, [fm_dgy]            ; pointer is now: XOR only erases what it drew,
    mov cx, ax                  ; and the pointer moves between the two calls
    add cx, 95                  ; a 96 x FM_ROW_H ghost: wide enough to read
    lea dx, [bx+FM_ROW_H-1]     ; as "a row", narrow enough not to swamp a
                                ; 320px window
    mov bp, vga_xor_rect_vram   ; cw_mem_disp's `call bp`, through the
    call ct_cw_mem_disp         ; .cold door (vsp1 r2-big, -2). It
    jmp kretc_bp                ; clips, so the screen edges are free

; -----------------------------------------------------------------------------
; fm_dgdrop - resolve the release point and move the dragged entry there
; out: nothing; clobbers everything (fm_drag saved what it needs)
;
; The target is a folder if the pointer is on one, and the window's own
; folder otherwise - dropping on a file, on a blank row or on the header all
; mean "into the folder you can see". A drop onto the folder we came from is
; a no-op rather than a copy-and-delete of everything into itself.
; -----------------------------------------------------------------------------
fm_dgdrop:
    mov cx, [mouse_x]
    mov dx, [mouse_y]
    KDOOR wm_hit                ; BX = the window under the point, 0 = none
    or bx, bx
%ifdef OS88_SHORTCUTS
    jz .desk                    ; the bare desktop: a SHORTCUT (SPEC.md 26.8)
%else
    jz .out
%endif
                                ; is it a DISK window? fmv_winof goes the
                                ; other way (block -> window), so the test is
    KDOOR inst_win_owner        ; the instance that owns it - which clobbers
                                ; DI alone, so CX and DX are not banked round
                                ; it (kernel size pass 17)
    or di, di
    jz .out
    cmp byte [di+I_KIND], KIND_FILES
    jne .out

    call fm_relayout            ; content-relative, for fm_hit - and BX is
                                ; still the window, so fm_layout's own first
                                ; act (fm_vp_set) publishes THAT window's
                                ; mirrors. This site called fm_vp_set itself
                                ; immediately beforehand, which was the same
                                ; call twice

    call fm_vpdrv
    mov [fm_dgdrv], al          ; BANKED: fm_hit clobbers AX, and the target
                                ; drive has to outlive it. Leaving it in AL
                                ; is what made every drop paste to a garbage
                                ; drive, fail FERR_NODISK and look inert
%ifdef OS88_FAT32
    mov ax, [di+FS_CWDH]        ; BX:[dsk_ch] - FS_CWD_LD through the AX
    mov [dsk_ch], ax            ; that is free here (kern_mega size pass 3)
%endif
    mov bx, [di+FS_CWD]
    call fm_hit                 ; AX = directory index, CF=1 = not a row
    jc .have
    call fmv_gdtype             ; SI -> the staged entry (SPEC.md 19); BX is
    jb .have                    ; fmv_get_dir's to keep (kernel size pass 16)
    mov bx, [si+18]             ; a folder (or '..'): into THAT one
    LST_HI si                   ; ...whole: the listing's high word (19.12.6)
%ifdef FM_MSEL
    jne .have                   ; ('..' is never in a list: fm_armset's walk)
    cmp word [fcp_lcnt], 0      ; a LIST dropped on one of its OWN folders,
    je .have                    ; in the window it came from: refused here,
    push bx                     ; because the list would run every entry
    call fmv_winof_vp           ; before that one and then stop on it
                                ; (SPEC.md 22.27). BX = the hit window
    cmp bx, [fm_dgwin]
    pop bx
    jne .have
    call fm_misin               ; DI = its block, AX = the row; CX clobbered
    jnz .out                    ; ZF = 0: a member - the drag goes nowhere
%endif
.have:
%ifdef OS88_SHORTCUTS
    call fm_mods                ; ALT HELD: a LINK to it there, and nothing
    test al, 8                  ; moved or copied (SPEC.md 26.10.4) - into
    mov al, [fm_dgdrv]          ; its own folder too, which is where a link
    jz .noalt                   ; is most often made. The Cut the drag armed
    mov dx, bx                  ; is disarmed, as a desktop drop's is (.dsc)
%ifdef OS88_FAT32
    mov cx, [dsk_ch]            ; ...and its high word (SPEC.md 19.12.3)
%endif
    mov ah, SC_OP_LNK           ; CTRL.DRV writes it, as it writes a shortcut
    jmp short .dsc
.noalt:
%else
    mov al, [fm_dgdrv]
%endif
    cmp al, [fcp_cbdrv]           ; the same folder it came from? then the
%ifdef FM_MSEL
    jne .xdrv
%else
    jne .go                     ; drag went nowhere and there is nothing
%endif
    cmp bx, [fcp_cbcwd]           ; to do - not a copy of it into itself
%ifdef OS88_FAT32
    jne .go
    mov cx, [dsk_ch]            ; (CX: the drop's, spent at the top, and
    cmp cx, [fcp_cbcwh]         ; fcp_paste's is not an input)
%endif
    je .out
%ifdef FM_MSEL
    jmp short .go
.xdrv:                          ; ANOTHER DRIVE: a drag there is a COPY, as it
    mov byte [fcp_cbop], FCP_COPY   ; is in every file manager (SPEC.md 22.27)
%endif
.go:
    push bx                     ; (AX: fm_vp_set writes DI and nothing else
    mov bx, [fm_dgwin]          ; the paste result is reported on the window
    call fm_vp_set              ; the drag STARTED in, which is where the
    pop bx                      ; user is looking. AX it keeps - kernel size
                                ; pass 17)
    call fcp_paste
    jmp fm_paste_res
%ifdef OS88_SHORTCUTS
.desk:
    ; The drag armed a CUT the moment it began (fm_drag's .begin), and a drop
    ; on the desktop pastes nothing - so the clipboard is DISARMED here, even
    ; when CTRL.DRV cannot be read, or a Paste in another folder later would
    ; move the original out from under the shortcut just made of it.
    mov ah, SC_OP_NEW           ; CTRL.DRV makes a SHORTCUT of it out of the
.dsc:                           ; drag's own state and writes SYSTEM.CFG
    mov byte [fcp_cbop], FCP_NONE
    jmp sc_modcall
                                ; (SPEC.md 26.8.4); the gfx lock is held, and
                                ; CX,DX are still the RELEASE point read
                                ; above - the module may take seconds to load
%endif
.out:
    ret

; -----------------------------------------------------------------------------
; fm_paste_res - spend a Cut/Copy/Paste step's answer (SPEC.md 22.3)
; in:  AL = FCPS_*; [fm_vp] published; gfx lock held
; out: nothing; clobbers BX, CX, DX, SI (every caller's frame or contract
;      covers them: fm_docmd clobbers everything, fm_editkey and fm_drag are
;      ladders, and DESK.DRV's drop returns through its own); AX and DI kept
;
; Three outcomes, and only one of them is a pause. A pause arms FS_EDIT = 4
; on the acting window - the Delete confirmation's mechanism, with a third
; answer - and the name it is asking about goes into fm_onam for the same
; reason Delete's does: the status line has to be able to SAY it, and every
; other copy of a name in this module is painter scratch.
; -----------------------------------------------------------------------------
fm_paste_res:
    push ax
    push di
    cmp al, FCPS_ASK
    jne .done                   ; (the pause FIRST: the pass below is too long
                                ; for a short jump over it - kernel size
                                ; pass 18)
.ask:                           ; SI and CX unbanked (kernel size pass 18,
    mov si, fcp_fname           ; -4): the header says they are clobbered, and
    mov di, fm_onam             ; no caller reads either - fm_docmd reloads SI,
    mov cx, 13                  ; fm_editkey and fm_drag leave by the ladder,
    call fcp_ncopy              ; and DESK.DRV's drop never asks
    mov di, [fm_vp]
    cmp byte [di+FS_EDIT], 4    ; the NEXT question of the SAME paste is not
    jne .arm                    ; an abandonment: clear it here, so the
    mov byte [di+FS_EDIT], 0    ; fm_edit_end inside fm_edit_arm does not end
.arm:                           ; the operation it is re-asking about
    mov al, 4                   ; the replace question (SPEC.md 22.3)
    call fm_edit_arm
    pop di
    pop ax
    ret
.done:
    call fm_edit_end            ; whatever was armed is spent
    push ax                     ; the FCPS_*, across the pass below
    ; THE COHERENCE PASS THIS OPERATION OWES, and then its pixels: both were
    ; routines called from here alone (fmv_reload_all, fmv_repaint_all) and
    ; are written here (kernel size pass 18, -16) - two ladder frames for a
    ; caller that banks AX and DI itself and clobbers the rest. Their headers:
    ; fmv_reload_all - re-list every Disk window the operation COULD have changed,
    ;                  each from its own (drive, folder)
    ; in:  the operation record (fcp_op, [fcp_drv], [fcp_ddrv]) still describes
    ;      the paste that just ended - fm_paste_res is the one caller
    ; out: nothing (all registers preserved); the pending union (wm_dmg_x1..) holds
    ;      the frames of the VISIBLE ones, for fmv_repaint_all
    ;
    ; The coherence pass a multi-file operation owes (SPEC.md 22.3). fmv_bcast
    ; reaches only the windows on the CURRENT (drive, cwd), which after a tree
    ; walk is wherever the walk happened to stop - and a paste changes the
    ; destination folder, a Cut's source folder, and every folder it created on
    ; the way down.
    ;
    ; **NOT EVERY WINDOW, THOUGH** (SPEC.md 22.3.1). It re-listed them all, and a
    ; COPY writes nothing on its source volume - so the Disk window the file was
    ; copied FROM paid a full mount for a listing that could not have changed,
    ; which on a floppy is the FAT and the root read again, a seek back to
    ; cylinder 0 and an icon harvest: measured, the two slowest `int 13h` of a
    ; floppy-to-C: paste after its data. A window is re-listed when either
    ;   - it is DIRTY: fmv_mark marked it, which dskw_sync does for every folder
    ;     any write of this operation touched - and for any write before it that
    ;     no refresh has collected yet, so a debt the old pass paid by accident is
    ;     still paid; or
    ;   - it shows a VOLUME THIS OPERATION WROTE: the destination, and the source
    ;     too when it was a Cut. Not the folder, the volume: the status line's
    ;     Free figure (SPEC.md 22.7) is the volume's, so a window on another
    ;     folder of it is stale too.
    ; A window neither describes is left exactly as it was, cache and pixels.
    mov si, wm_dmg_x1           ; the repaint owes exactly what is re-listed:
    KDOOR wm_rect_empty         ; the union starts EMPTY - wm.inc's own empty
                                ; box, x1/y1 7FFFh and x2/y2 -1, which the
                                ; first rect wm_runion folds in takes whole
                                ; (kernel size pass 20: wm.inc's two, by the
                                ; door, for the open-coded seed and compares).
                                ; IN wm_dmg_x1..y2 ITSELF, the rect wm_dmg_wins
                                ; reads below (kernel size pass 21, -8 .bss and
                                ; the 15-byte copy): nothing between here and
                                ; there paints or unlocks - the re-list is a
                                ; mount and a store under the lock this holds,
                                ; and only a paint pass writes that rect, each
                                ; one setting it first. A static walk of the
                                ; calls from fmv_hload and fm_sayerr reaches
                                ; no writer of it, no gfx_unlock and no
                                ; wm_draw_win (docs/plans/completed/ksp21/files.md)
    call fmv_ifirst
    jc .rdone
.scan:
    mov di, [si+I_SPTR]
    cmp byte [di+FS_DIRTY], 0
    jne .owed                   ; marked by a write: owed whatever its volume
    mov al, [di+FS_DRV]
    cmp al, [fcp_ddrv]
    je .owed                    ; ...the destination volume
    cmp byte [fcp_op], FCP_CUT
    jne .next                   ; a Copy wrote nothing anywhere else
    cmp al, [fcp_drv]
    jne .next                   ; ...and a Cut, the source volume too
.owed:
    push si
    mov si, [si+I_WIN]          ; a HIDDEN window has no pixels to correct -
    test byte [si+W_FLAGS], 2   ; fm_focus rebuilds those when it is shown
    jz .nopix
    KDOOR wm_win_rect              ; AX/BX/CX/DX = its frame, inclusive
    mov si, wm_dmg_x1           ; (the window is spent: SI is popped below)
    KDOOR wm_runion             ; ...grown into the pending union (signed, as
                                ; every rect wm.inc unions)
.nopix:
    pop si
%ifndef KERN_SMALL
    push word [fm_vinst]        ; THIS window acts for the re-list: kern_big's
    mov [fm_vinst], si          ; fmv_owner reads it, and a grow of another
%endif                          ; instance's claim is refused (a drop acts as
                                ; the SOURCE, and the destination is owed)
    call fmv_hload              ; resets FS_SEL/FS_SCRL, which is honest:
    mov byte [di+FS_DIRTY], 0   ; every index into the old listing is
                                ; meaningless now. The refresh debt (22.8)
                                ; goes with it: fmv_repaint_all is the other
                                ; half of this pass and puts every visible
                                ; window's pixels where its cache now is.
                                ; NO inner bank: fmv_load pushes AX, BX, CX,
                                ; DX, SI and DI and pops all six
%ifndef KERN_SMALL
    pop word [fm_vinst]         ; ...and the acting window back
%endif
.next:
    call fmv_inext
    jnc .scan
.rdone:
    pop ax
    cmp al, FCPS_ERR
    jne .all
    mov al, [fcp_err]
    call fm_sayerr              ; SPEC.md 59
.all:
    ; ...THE PIXELS. The reload moved every window's CACHE; their PIXELS are
    ; still the old listing, and a paste is the one operation that can change
    ; three windows at once - so it owes those windows, and nothing else on
    ; the screen. The caller's own repaint then lands on top of ours, which is
    ; one window against the disk I/O this operation has already done.
    ; fmv_repaint_all - put the PIXELS of every Disk window fmv_reload_all just
    ;                   re-listed where it put their caches (SPEC.md 22.3)
    ; in:  the gfx lock HELD - both callers are inside one (the drag loop keeps
    ;      it to the end, and the replace answer is a W_ONKEY callback), which is
    ;      also why the wm_paint_all this replaced was called bare
    ; out: nothing (all registers preserved)
    ;
    ; One wm_paint_dmg per Disk window (SPEC.md 11.91), and it replaced a
    ; wm_paint_all. An operation that changed three listings owes three windows
    ; and whatever overlaps them - not the desktop dither, not the drive zones,
    ; not every other application on screen. On the measured case, a file dragged
    ; between two Disk windows, that is 245 glyphs down to 96.
    ;
    ; **ONE call over their union, not one call per window**, and the difference
    ; is not subtle: wm_paint_dmg redraws a marked window WHOLE, so a per-window
    ; loop redraws each overlapping neighbour once per pass - two overlapping Disk
    ; windows cost four window paints, which measured WORSE than the wm_paint_all
    ; it was meant to replace. Inside one call the marking is transitive and every
    ; window is painted exactly once.
    ;
    ; **wm_dmg_wins and not wm_paint_dmg**, because a paste REVEALS nothing: no
    ; window moved, none was hidden, only contents changed. So there is no
    ; desktop to put back, no drive zone to redraw and no chrome to correct -
    ; only windows. wm_dmg_wins is 11.91's mark-and-draw pass on its own, the
    ; same one wm_dock_under borrows, and skipping the other three steps is what
    ; takes the union of two Disk windows from "very nearly a wm_paint_all" to
    ; the windows themselves.
    ;
    ; The windows are still redrawn WHOLE rather than in place, and that is the
    ; granularity rule (SPEC.md 11.3) rather than laziness: fm_repaint is one big
    ; fill plus ~40 font_strs, the fill clips per pixel and the glyphs per cell,
    ; so a window partly covered by another would come back with blank rows
    ; wherever a clip edge crossed it.
    ;
    ; **THE UNION IS fmv_reload_all's**, and there is no walk here any more
    ; (SPEC.md 22.3.1). This walked wm_zord for every visible Disk window, which
    ; was right while the reload re-listed every one of them; once it re-lists
    ; only the windows the operation could have changed, a separate walk would
    ; have to re-derive that predicate - after the reload had already cleared the
    ; FS_DIRTY half of it. So the reload folds each visible window it re-lists
    ; into the union as it goes, and this commits it. A window the paste did not
    ; touch is not repainted, and it keeps exactly the pixels it had.
    cmp word [wm_dmg_y2], 0     ; still fmv_reload_all's EMPTY union: no
    jl .out                     ; window's bottom edge is above row 0 - the
                                ; menu bar is there - so -1 is nothing folded.
                                ; It IS 11.91's rect: the pass below is the
                                ; only part of it we want, so there is no
                                ; wm_paint_dmg to do the clamping for us - and
                                ; none is needed, because every rect folded in
                                ; came from wm_win_rect and a window is
                                ; already on the screen (SPEC.md 11)
    KDOOR wm_dmg_wins
%if wm_dmg_y1 != wm_dmg_x1+2 || wm_dmg_x2 != wm_dmg_x1+4 || wm_dmg_y2 != wm_dmg_x1+6
  %error "fm_paste_res folds its union into wm_dmg_x1..y2 as wm_runion's rect: four words in that order"
%endif
.out:
    pop di
    pop ax
    ret



; -----------------------------------------------------------------------------
; fm_stage_onam - capture the entry Rename/Delete is about to act on
; in:  AX = directory index, already checked against FS_N
; out: fm_onam = its NUL-terminated 8.3 display name, [fm_odir] = 1 when the
;      SPEC.md 19 type word says folder. All registers preserved.
;
; The copy out of fm_name is the whole point: fm_name is rewritten for every
; row fm_draw_core draws, so a confirm line that merely pointed at it would
; be asking about whichever entry the last repaint happened to end on.
; -----------------------------------------------------------------------------
fm_stage_onam:
    call kentc_di
    call fm_stage_name          ; fm_name + [fm_ftype]
    mov si, fm_name
    mov di, fm_onam
    mov cx, 12                  ; a display name is 12 chars at most (19)
    call fm_ncpy
.typed:
    xor ax, ax                  ; (AX is banked)
    cmp word [fm_ftype], 2
    jne .odir
    inc ax                      ; Delete must call dskw_rmdir for this one
.odir:
    mov [fm_odir], al
.out:                           ; ...and fm_edit_seed's tail too
    jmp kretc_di

; -----------------------------------------------------------------------------
; fm_edit_arm - hand the status-line editor to one window (SPEC.md 22)
; in:  AL = mode (1 = new folder, 2 = rename, 3 = delete); the window is
;      [fm_vp]'s, which it loads into DI itself - every caller had DI = [fm_vp]
;      already, so DI comes back as it went in (kernel size pass 9)
; out: nothing (all registers preserved)
;
; Arming disarms every other window, because the name being typed - and the
; name Rename/Delete was armed on - are ONE module-global buffer each: only
; the front window is sent keys, so a second armed window could never receive
; any, but it WOULD keep drawing "New folder:" with this window's characters
; in it, or a confirmation about this window's file.
; -----------------------------------------------------------------------------
fm_edit_arm:
    mov di, [fm_vp]
    call fm_edit_end
    mov [di+FS_EDIT], al
    mov byte [fm_cmdchg], FMD_LINE  ; ...and the prompt IS the whole change: no
                                ; row moves, the selection stays where it is,
                                ; and the header, the icons and the buttons
                                ; are untouched. fm_docmd spends this; a
                                ; caller that is not fm_docmd simply leaves
                                ; it set for the next one to clear, which
                                ; fm_docmd does before every dispatch
    cmp al, 2                   ; RENAME starts from the name the file has
    je fm_edit_seed             ; (SPEC.md 22.10). Modes 1 and 4 - New Folder
    ret                         ; and the replace question - start empty

; -----------------------------------------------------------------------------
; fm_edit_seed - start a rename from the current name's STEM (SPEC.md 22.10)
; in:  fm_onam = the target's display name (fm_stage_onam has run)
; out: nothing (all registers preserved)
;
; The stem only. An extension is the part of a name a user almost never means
; to change and would otherwise have to retype exactly, so it is left off the
; buffer and fm_extkeep puts it back at commit - which also means typing one
; is how you CHANGE it. Bounded by the same 12 characters fm_editkey allows.
; -----------------------------------------------------------------------------
fm_edit_seed:
    call kentc_di
    mov si, fm_onam
    mov di, fm_ebuf
    xor cl, cl
.cp:
    lodsb                       ; DF=0 per SPEC.md 1
    or al, al
    jz .end
    cmp al, '.'
    je .end
    mov [di], al                ; mov/inc, never stosb: ES is not DS here
    inc di
    inc cl
    cmp cl, 12
    jb .cp
.end:
    mov byte [di], 0
    mov [fm_elen], cl
    jmp short fm_stage_onam.out ; the same kentc_di epilogue

; -----------------------------------------------------------------------------
; fm_extkeep - no extension typed? keep the one it had (SPEC.md 22.10)
; in:  fm_ebuf/fm_elen = the typed name, fm_onam = the old one
; out: nothing; fm_ebuf/fm_elen may grow
; clobbers: AX, BX, SI, DI, flags
;
; Only when the user typed no '.' at all. Typing one - including a trailing
; '.' with nothing after it - is how the extension is changed or dropped, so
; theirs always wins. Bounded at 12, and a name with no room for an extension
; is left as typed for dskw_name83 to judge.
; -----------------------------------------------------------------------------
fm_extkeep:                     ; (no frame: fm_edit_commit reloads SI and
                                ; DI after it and reads nothing else - pass 15)
    call fm_hasdot
    jc .out                     ; the user typed one: theirs wins
    mov si, fm_onam
.find:
    lodsb
    or al, al
    jz .out                     ; the old name had no extension either
    cmp al, '.'
    jne .find                   ; SI now points AT the old extension
    mov bl, [fm_elen]
    xor bh, bh
    cmp bl, 12
    jae .out                    ; no room for the '.', let alone what follows
    lea di, [bx+fm_ebuf]
    mov al, '.'                 ; the dot is the loop's first store
.cp:
    mov [di], al
    inc di
    inc bl
    lodsb
    or al, al
    jz .term
    cmp bl, 12
    jb .cp
.term:
    mov byte [di], 0
    mov [fm_elen], bl
.out:
    ret

; -----------------------------------------------------------------------------
; fm_edit_end - leave the editor (internal; also the "cancel" path)
; in:  nothing
; out: nothing (all registers preserved)
;
; Clears EVERY block's flag rather than the acting window's: the buffer is
; shared, so a click that cancels an edit may well land in a different window
; from the one that armed it.
; -----------------------------------------------------------------------------
fm_edit_end:
    call kentc_di               ; (AX and DX were pushed round two branches
    mov al, FDH_BANK            ; below; the ladder banks them once) - and a
    call fdlg_hook              ; Save chooser's name outlives the prompt
                                ; that ends here: fm_ebuf is everybody's
                                ; (SPEC.md 38.5)
    mov di, fm_pool
    mov cx, FM_NSLOT
    mov ax, [fdlg_blk]          ; WHILE A CHOOSER IS UP ONLY ITS PROMPT ENDS
    or ax, ax                   ; (SPEC.md 38.5): the requester can be a Disk
    jz .clr                     ; window part-way through a prompt that OWNS
    xchg ax, di                 ; something - Clone to an image is mode 7
    mov cl, 1                   ; with DISKOPS.DRV's claim behind it - and a
.clr:                           ; click in the chooser ending that one freed
                                ; the claim and failed the save it asked for.
                                ; So the walk is the chooser's block alone
    mov al, [di+FS_EDIT]
    ; A format confirmation ending is where FORMAT.DRV goes back (SPEC.md
    ; 2.8.3). Here rather than at the four paths that end one, because this
    ; is what all four go through - and it is the moment nothing of the image
    ; is on the stack, which is the whole rule about dropping a module.
    ;
    ; Gated on a format mode actually having been armed, so an ordinary
    ; rename or delete ending costs a compare. fm_edit_arm calls this too, so
    ; without the gate arming the confirmation would drop the image the probe
    ; had just loaded and the status line would read it back off the floppy.
    cmp al, 4                   ; a replace question ABANDONED rather than
    je .pastegone               ; answered - a click, a right-click, another
                                ; prompt - leaves the paste SUSPENDED: the copy
                                ; buffer claimed, [fcp_busy] set and, on
                                ; kern_small, FILECP.DRV's image held
                                ; (SPEC.md 22.3.0)
    cmp al, 7
    je .clonegone               ; ...and a CLONE ending is where its claim and
    cmp al, 5                   ; DISKOPS.DRV both go back (SPEC.md 22.21.2),
    je .fmtgone                 ; here for the same reason and in the same
    cmp al, 6                   ; order: CLV_FREE before the drop, because
    jne .clrit                  ; dropping first frees the code that frees
                                ; the claim
    mov ax, [fm_swapwho]        ; mode 6 serves TWO modules (SPEC.md 22.21.4)
    dec al                      ; and a cancel owes the one that was ASKED FOR:
    jnz .fmtgone                ; [fm_swapwho] 0, the formatter's. Then the
    dec ah                      ; cloner's, AH = [fm_fmtstep] (0 or 1, the
    jnz .clrit                  ; byte after): step 1 means the step-0 Enter
                                ; loaded DISKOPS.DRV - dropping MOD_FMT here
                                ; instead left its 4KB claim resident forever.
                                ; (One word read, kernel size pass 20: AX is
                                ; reloaded at .clr for the next block.)
                                ; Step 0 loaded NOTHING, and .clonegone's
                                ; clo_call would LOAD the module to free it.
                                ; ...and step 1 FALLS into .clonegone, which
                                ; is why it is first of the three and the
                                ; format's drop last, falling into .clrit
                                ; (kernel size pass 21, -2)
.clonegone:
    mov dl, CLV_FREE
    call clo_call
    call clo_drop
    jmp short .clrit
.pastegone:
    cmp byte [fcp_busy], 0      ; a stale mode 4 in a REUSED pool block owes
    je .clrit                   ; nothing - and on kern_small asking would
                                ; load the image back to find that out
    xor al, al                  ; "stop": fcp_stop hands the copy buffer
    call fcp_answer             ; back, clears [fcp_busy] and pays the
                                ; listing debt - and fcp_pfin then drops the
    jmp short .clrit            ; image, FCPS_DONE not being FCPS_ASK
.fmtgone:
    call fm_fmt_drop
.clrit:
    mov byte [di+FS_EDIT], 0
    add di, FS_SIZE
    loop .clr
    mov [fm_elen], cx           ; ...and [fm_ebuf]'s first byte: an empty
    jmp short fm_repaint.done                ; name of no length, in one store - of the
                                ; zero the `loop` left in CX (kernel size
                                ; pass 18, -2)

; -----------------------------------------------------------------------------
; fm_cfill - white-fill SI's own content box (the Note Pad idiom, SPEC.md 11)
; in:  SI = the window; the gfx lock held
; out: nothing useful; AX, BX, CX and DX clobbered - both callers bank all four
;      and both re-set BX immediately afterwards
;
; A SELF-INITIATED repaint has to do this because wm_paint_all is not doing it.
; fdlg_repaint's copy was these twelve instructions to the byte, comments and
; all.
; -----------------------------------------------------------------------------
fm_cfill:
    mov bx, si
    call ct_cw_wm_content         ; AX = x1, DX = y1
    mov cx, [bx+W_X]
    add cx, [bx+W_W]
    dec cx                      ; CX = x2
    dec cx
    push dx
    mov dx, [bx+W_Y]
    add dx, [bx+W_H]
    dec dx                      ; DX = y2 (two `dec` are a byte under a
    dec dx                      ; `sub dx, 2`, and gfx_fill reads no flag:
    pop bx                      ; kernel size pass 21). BX = y1
fm_wfill:                       ; ...which is also every WHITE fill in this
    mov byte [gfx_color], CWHITE ; file: one entry, so the pen and the call are
    jmp ct_cw_gfx_fill          ; spelled once (AX..DX = the rect)

; -----------------------------------------------------------------------------
; fm_repaint - white-fill own content, then redraw everything
; in:  SI = window ptr (gfx lock held by caller)
; out: nothing
; clobbers: nothing (flags only)
; The Note Pad onkey idiom (SPEC.md 22): W_PAINT gets a pre-filled content
; from wm_paint_all, but self-initiated repaints must fill it themselves -
; from the LIVE record: the window resizes (SPEC.md 11.1).
;
; A pending retitle is spent here (SPEC.md 11.92) and costs 17 rows. It used
; to be [fm_full], which escalated this call to the whole FRAME - the window's
; CAPTION lives there, and a content repaint never touches it, so a folder
; change would otherwise leave the title bar naming the folder we just left.
; That escalation redrew this window whole and every window overlapping it,
; and before that it was wm_paint_all: the desktop, both drive zones, the
; chrome and every other window, to correct one string.
; -----------------------------------------------------------------------------
; fm_repaint_bx: the same, with the `mov si, bx` its callers
; spelt at the call (kernel size pass 14: it falls into the body)
fm_repaint_bx:
    mov si, bx
fm_repaint:
    call kentc_di

    and word [si+W_FLAGS], ~WF_STALE & 0xFFFF
                                ; THE PIXELS DESCRIBE THE LISTING AGAIN (SPEC.md
                                ; 11.96.16.1), so this window may be banked once
                                ; more. fmv_store sets the bit at the one place
                                ; a listing is replaced and this is the one
                                ; place the window is drawn from it - which is
                                ; why the clear is HERE and not in wm_draw_win:
                                ; every navigation calls fm_repaint directly,
                                ; so a kernel-side clear left a Disk window
                                ; permanently stale and permanently uncached,
                                ; which is the bug this whole section is about
                                ; wearing the fix's clothes. The three cheap
                                ; painters (fm_rows_only, fm_scrollpaint,
                                ; fm_status_only) deliberately do NOT clear it:
                                ; a strip made current says nothing about the
                                ; rest

    ; A PENDING RETITLE, spent on the screen first (it was fm_title_flush,
    ; written at its one call - kernel size pass 14; AX and BX are dead until
    ; fm_cfill clobbers them, so its bank goes too). W_TITLE already points
    ; at the bytes fm_settitle rewrote, so wm_title_set is told to leave it
    ; alone (AX = 0) and just correct the strip
    mov bx, [fm_tdirty]
    or bx, bx
    jz .titled
    xor ax, ax                  ; (the zero is the store's too)
    mov [fm_tdirty], ax
    KDOOR wm_title_set
.titled:
    call fm_cfill               ; white-fill content (the Note Pad idiom)

    mov bx, si
    call fm_draw_core
    KDOOR wm_grow_paint              ; the white fill above erased the grow box;
                                ; BX is still the window ptr (SPEC.md 11.1)
.done:
    jmp kretc_di


; -----------------------------------------------------------------------------
; fm_draw_icon16 - one entry's 16x16 icon, with the generic fallback
; in:  AX = directory index, CX = x, DX = y (absolute, gfx lock held)
; out: nothing (all registers preserved)
; fmv_get_icon stages the entry from THIS window's cache (SPEC.md 22.1); an
; all-zero entry (the 32 words OR to 0) falls back to built-in ico_app16.
; -----------------------------------------------------------------------------
fm_draw_icon16:
    push ax                     ; NOT kentc_di: once a row on the scroll-paint
    push bx                     ; path (fmv_copy_in's reason)
    push cx
    push si
    call fmv_get_icon           ; SI -> staged 64-byte icon body
    xor ax, ax                  ; --- IS IT ALL ZEROS? (SPEC.md 25) The 32
    mov bx, 62                  ; words OR'd, last first, SI and CX left as
.orw:                           ; draw16 wants them: BX is ours to spend. It
    or ax, [si+bx]              ; was fm_icon_blank, a framed routine with
    dec bx                      ; this one caller (kernel size pass 15, -9,
    dec bx                      ; and the call, frame and two `inc si` a word
    jns .orw                    ; fewer clocks)
    or ax, ax                   ; ZF=1 = nothing earned an icon: the built-in
    jz .noicon                  ; ico_app16 is the answer
    call KERNEL_SEG:cw_icon_draw16 ; body-only table entry (SPEC.md 25)
    jmp .done
.noicon:
    mov si, ico_app16           ; the built-in app icon (library record)
    call KERNEL_SEG:cw_icon_draw
.done:                          ; ...and fm_stage_name's tail too
    pop si
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; fm_stage_name - stage a directory entry's name, type and size
; in:  AX = directory index
; out: fm_name = NUL-terminated copy of the 16-byte name field (which is
;      NUL-PADDED, not NUL-terminated - the copy forces a terminator),
;      [fm_ftype] = the SPEC.md 19 type word, [fm_fsize] = size in bytes.
;      All registers preserved.
; The type comes out with the name because both callers need it and the
; entry is staged only once: fm_open_sel branches on it and the list row
; suppresses the size column for a folder.
; -----------------------------------------------------------------------------
fm_stage_name:
    push ax                     ; once a row too, and fm_draw_icon16's pops
    push bx
    push cx
    push si
    call fmv_get_dir            ; SI -> staged 32-byte entry (SPEC.md 19),
                                ; out of this window's cache (SPEC.md 22.1)
    mov bx, fm_name
    mov cx, 16
.copy:
    lodsb                       ; DF=0 on entry per SPEC.md 1
    mov [bx], al
    inc bx
    loop .copy
    mov byte [fm_name+16], 0
    mov ax, [si]                ; type word (entry offset 16; SI advanced
    mov [fm_ftype], ax          ; past the name)
    mov ax, [si+4]              ; size dword (entry offsets 20/22)
    mov [fm_fsize], ax
    mov ax, [si+6]
    mov [fm_fsizeh], ax
    jmp short fm_draw_icon16.done   ; the same four pops

; -----------------------------------------------------------------------------
; fm_draw_core - draw the whole content (header, buttons, rows or grid,
; scroll bar, selection, status)
; in:  BX = window ptr (content already white, gfx lock held)
; out: nothing
; clobbers: nothing (flags only)
; Layout comes from fm_layout - nothing here may assume 320x200 (SPEC.md
; 22). Row area and scroll bar are omitted when fm_fit = 0; each button
; is drawn only when it fits (Refresh: cw >= 76, view toggle: cw >= 142),
; and the header is truncated to stop 8px short of the leftmost button.
; -----------------------------------------------------------------------------
fm_draw_core:
    call kentc_bp               ; KENT: push ax..bp







    call fm_layout

    ; --- header line ---
%if FS_MOK != FS_DRV + 1
  %error "fm_draw_core reads the drive and its mount verdict as ONE word"
%endif
    mov di, fm_hdrbuf
    mov bx, [fm_ldrv]           ; BL = the drive, BH = [fm_lmok]
    mov si, fm_s_nodisk         ; "No os8088 disk (X:)"...
    or bh, bh
    je .hdrlead
    mov si, fm_s_drive          ; ...or "Drive X:  N files": ONE letter
.hdrlead:                       ; between two leads and two tails
    call fm_scat
    lea ax, [bx+'A']
    mov [di], al
    inc di
    or bh, bh
    je .badhdr
    mov si, fm_s_colsp
    call fm_scat
    ; THE COUNT: this window's listing MINUS its parent link (19.5) - '..' is
    ; a way out, not a file. Asked of the LISTING rather than derived from
    ; FS_CWD, because those two can disagree for exactly one mount:
    ; dsk_up_open gives an unreadable '..' the root as its target rather than
    ; dropping the row (SPEC.md 19.5), and a window can also be showing a
    ; cache taken before it moved. One staged entry per paint is cheaper than
    ; a mirror that could be wrong. (It was fm_nfiles, written at its one call
    ; - kernel size pass 14 - and SI is reloaded two lines below, so its bank
    ; goes too)
    mov ax, [fm_lnf]
    or ax, ax
    jz .nfiles                  ; an empty listing has no entry 0 to stage
    push ax
    xor ax, ax
    call fmv_get_dir            ; is entry 0 the parent link, or a real one?
    cmp word [si+16], 3
    pop ax
    jne .nfiles
    dec ax
.nfiles:                        ; AX = entries the user would call files
    call fm_utoa
    xchg dx, ax                 ; DX = the count (fm_utoa keeps AX; fm_scat
    mov si, fm_s_files          ; spends AL), DX free until the pen below
    call fm_scat
    dec dx                      ; ONE file: "1 file", the plural's 's' cut
    jnz .hdrtrunc               ; off where it lies, in front of the NUL -
    mov [di-1], dh              ; DH is 0 here (7 bytes, and no second string)
    jmp short .hdrtrunc
.badhdr:
    mov word [di], ':' | (')' << 8)
    mov byte [di+2], 0
.hdrtrunc:
    ; truncate to (leftmost drawn button - 8)/8 chars (SPEC.md 22)
    mov ax, [fm_cw]
    cmp ax, 142
    jl .hnoview
    sub ax, 136
    jmp .hdrcut
.hnoview:
    cmp ax, 76
    jl .hdrcut                  ; no buttons: bound by cw itself
    sub ax, 68
.hdrcut:
    sub ax, 16                  ; text starts at x=8, so ending 8px short
    call fm_cells               ; of the button means chars <= (b-16)/8, and
    mov si, ax                  ; never past the buffer: at FM_HDRMAX-1 the
    mov byte [fm_hdrbuf+si], 0  ; byte is the staged string's NUL or after it
                       ; (no pen: font_run takes its colours in AX
    call fm_pen8                ; and leaves [gfx_color] spent either way)
                                ; A MULTIPLE OF 8 (SPEC.md 11.94.3): the pen is
                                ; a fixed offset from a content origin the
                                ; kernel now guarantees is byte-aligned, so 6
                                ; gave 11.94's win for this string straight
                                ; back. The truncation above moved with it -
                                ; the clearance to the buttons is measured from
                                ; this pen and 14 was 6's number
    mov dx, [fm_cy]
    add dx, 6
    mov si, fm_hdrbuf
    call fm_brun                ; OPAQUE: the content's own white

    ; --- the two header buttons (SPEC.md 22.18) ---
    ; Each is drawn only when it fits, and fm_btn1 answers that itself out of
    ; fm_btab - the same test the hit-tester makes, so "nothing invisible is
    ; ever clickable" is one description rather than two that agree.
%ifdef KERN_BIG
    mov al, FM_BREFRESH         ; ...and a chooser's button column (SPEC.md
.btns:                          ; 38.3), ids 3 to 5, which fm_btn1 draws for
    call fm_btn1                ; the chooser alone - fm_brect answers "no
    inc ax                      ; such button" for every other window
    cmp al, FM_BDRIVE
    jbe .btns
%else
    ; kern_small draws them by hand and never presses them: the shared
    ; control is KERN_BIG's (SPEC.md 13.8), and so is os88ui.inc's body
    cmp word [fm_cw], 76
    jl .nobtns
    mov byte [gfx_color], CBLACK ; the frame's pen, set HERE: the header's
                                ; font_run spent it (and an empty truncated
                                ; header run leaves it whatever it was)
    mov ax, 67                  ; abs x1 = cx + cw - 68 = rgt - 67
    call .sbtn
    add cx, 3                   ; 56px label centered in the 63px rect
    mov si, fm_s_refresh
    call fm_brun                ; OPAQUE: the content's own white

    cmp word [fm_cw], 142
    jl .nobtns
    mov ax, 135                 ; abs x1 = rgt - 135
    call .sbtn
    add cx, 11                  ; "Icons" = 40px -> x1+11
    mov si, fm_s_icons
    call fm_isicon
    je .vlabel
    add cx, 4                   ; "List" = 32px -> x1+15
    mov si, fm_s_list
.vlabel:
    call fm_brun                ; OPAQUE: the content's own white
.nobtns:
%endif

    call fm_draw_rows           ; the row area, the selection and the bar -
                                ; a proc of its own so a SCROLL can have them
                                ; without the header and the two buttons,
                                ; which a scroll never changes (SPEC.md 22.11)
    call fm_draw_status         ; the status line is a proc of its own so a
                                ; status-ONLY change - an editor prompt armed
                                ; or retired - can cost one line instead of a
                                ; whole content repaint (fm_status_only below)
%ifndef KERN_BIG
    mov al, FDH_PAINT           ; ...and a chooser's button column (SPEC.md
    call fdlg_hook              ; 38.3), right of everything above
%endif

    jmp kretc_bp

%ifndef KERN_BIG
; .sbtn - one of kern_small's two header buttons' frames, the two being the
; same 63x14 rectangle 68px apart (kernel size pass 20: they were two copies)
; in:  AX = how far its left edge is in from [fm_rgt]; [gfx_color] the pen
; out: AX = CX = that left edge, BX = [fm_cy] + 2, DX = [fm_cy] + 4 - the
;      label's pen, fm_brun's registers but SI. gfx_frame keeps them all
.sbtn:
    neg ax
    add ax, [fm_rgt]            ; x1 = rgt - in
    mov bx, [fm_cy]
    inc bx
    inc bx                      ; y1 = cy + 2
    mov cx, ax
    add cx, 62                  ; x2 = x1 + 62: rgt - 5, and rgt - 73
    lea dx, [bx+13]             ; y2 = cy + 15
    cmp byte [vid_kind], VID_CGA
    jne .thin_header
    call KERNEL_SEG:wm_button_frame_f
    jmp short .header_label
.thin_header:
    call ct_cw_gfx_frame
.header_label:
    mov cx, ax
    lea dx, [bx+2]              ; the label's baseline row, cy + 4
    ret
%endif

; -----------------------------------------------------------------------------
; fm_draw_rows - the row area, the selection and the scroll bar
; in:  fm_layout already run for the acting window; the content under this
;      band already erased; gfx lock held
; out: nothing
; clobbers: AX, BX, CX, DX, SI, DI, BP (fm_draw_core banked them)
;
; Everything fm_draw_core draws BETWEEN the buttons and the status line, and
; nothing else. Split out for SPEC.md 22.11: a scroll changes no pixel of the
; header, of either button or of the status line, so the paths that scroll
; call this and leave those alone - and cannot drift from the full painter,
; because there is only the one body.
;
; The rows themselves are fm_draw_rcore, which the scroll's middle tier
; (fm_scroll_by) calls without the selection and the bar: a jump of a
; windowful moves the THUMB and nothing else on the bar, so that tier moves it
; with fm_scrollpaint's own tail rather than erase and redraw the whole bar
; (kernel hot-paths pass 1).
; -----------------------------------------------------------------------------
; fm_draw_rcore - fm_draw_rows' rows or grid alone; [fm_fit] is NOT zero.
; Clobbers what fm_draw_rows does. (fm_draw_rows itself is below it, so that
; it falls into its own tail.)
fm_draw_rcore:
    mov ax, [fm_total]          ; shown = min(total - scroll, fit)
    sub ax, [fm_lscr]
    jns .sh
    xor ax, ax
.sh:
    cmp ax, [fm_fit]
    jbe .shok
    mov ax, [fm_fit]
.shok:
    mov [fm_shown], ax

    call fm_isicon
    jne .icons

    ; --- list rows ---
    mov [fm_rhi], ax            ; every visible row of them: AX is still
    xor ax, ax                  ; [fm_shown]
    mov [fm_rlo], ax
    jmp fm_draw_lrows           ; ...whose `ret` is this routine's

    ; --- icon grid ---
.icons:
    xor ax, ax
.irow:                          ; AX = the row: stored HERE, so the step
    mov [fm_vrow], ax           ; below is a register `inc` and not one of
    cmp ax, [fm_shown]          ; memory reloaded (kernel size pass 18: -3,
    jae .done                   ; and ~8 cycles a row the faster)
    xor ax, ax                  ; (.icell reloads AX)
    mov [fm_vcol], ax
.icell:
    mov ax, [fm_vrow]
    add ax, [fm_lscr]
    mul word [fm_cols]
    add ax, [fm_vcol]           ; AX = directory index
    cmp ax, [fm_lnf]
    jae .done                   ; past the last entry: grid done
    push ax
    mov ax, [fm_vrow]
    mov cx, [fm_vcol]
    call fm_cellxy              ; [fm_cellx]/[fm_celly] for this cell
    pop ax                      ; the index, which fm_draw_icon16 banks

    mov cx, [fm_cellx]          ; icon centered at cell +(32, 3)
    add cx, 32                  ; 32 is BOTH aligned and the exact centre of an
                                ; 80-wide cell, (80-16)/2. At FMI_CELL_W 78 the
                                ; centre was 31 = 7 mod 8, the worst phase there
                                ; is, so every grid icon paid ico_pass's third
                                ; framebuffer byte on both of its passes
                                ; (SPEC.md 22.11.1.1)
    mov dx, [fm_celly]
    add dx, 3
    call fm_draw_icon16
    call fm_stage_name
    mov byte [fm_name+9], 0     ; grid names: 9 chars max (SPEC.md 22)
    mov si, fm_name
    call ct_font_width
    mov cx, FMI_CELL_W
    sub cx, ax
    shr cx, 1                   ; centered under the icon
    add cx, [fm_cellx]
    mov dx, [fm_celly]
    add dx, 23
    call fm_brun                ; OPAQUE: the content's own white

    inc word [fm_vcol]
    mov ax, [fm_vcol]
    cmp ax, [fm_cols]
    jb .icell
    mov ax, [fm_vrow]
    inc ax
    jmp .irow
.done:
    ret

fm_draw_rows:
    ; --- rows / grid + scroll bar (only when at least one row fits) ---
    cmp word [fm_fit], 0
    je fm_draw_rcore.done       ; (a `ret` just above: in reach of a short jump)
    call fm_draw_rcore          ; ...and into the selection, the bar and the
                                ; edge
fm_draw_isel:                   ; fm_draw_rows' tail: the selection bar, drawn
    call fm_lsel_bar            ; by the same proc a selection CHANGE uses
                                ; (SPEC.md 22.2) - the cell in the grid

    ; --- the scroll bar, through the SHARED element (SPEC.md 13.10) ---
    ; It was 139 bytes of frame, two rules, two hand-plotted arrows, a grey
    ; track and a thumb - and fdlg.inc's 136 bytes of the same picture, a
    ; PIXEL apart in two places. There was an [fm_sbx1] here too, staged for a
    ; blit band fm_scrollpaint measures for itself; fm_sbset computes the same
    ; `[fm_rgt] - FM_SB_W + 1` into os88ui_ksb+0 two instructions later, so the
    ; word and the three instructions that fed it were both dead.
    call fm_sbset
    call os88ui_sbar            ; ...and on into the edge the bar is standing
                                ; on: fm_more_mark is the next instruction, so
                                ; the `jmp` that stood here went (kernel size
                                ; pass 18, -2)

; -----------------------------------------------------------------------------
; fm_more_mark - the row area's bottom EDGE, and whether the list runs past it
; in:  fm_layout already run for the acting window; at least one row fits;
;      gfx lock held
; out: nothing (all registers preserved)
;
; FM_EDGE_H content rows from [fm_listb], which nothing else in this window
; has ever written: the row band stops at fm_listb-1, the scroll bar and the
; selection bands stop with it, and the status line's text starts at
; [fm_staty] below them. They were white, and that is the whole complaint this
; answers - with no boundary at all the status line reads as more empty list,
; so a window whose listing is CUT OFF looks exactly like one showing every
; file it has. The scroll bar says otherwise, but a thumb filling its own
; track is a thing you have to go and look at.
;
;   fm_listb+FM_EDGE_CHV .. +2   a row of downward CHEVRONS when there are
;                                rows below the fold, white when there are
;                                not - one gfx_fill_pat, whatever the width,
;                                and STOPPING SHORT OF THE SCROLL BAR
;   fm_listb+FM_EDGE_RUL         the solid CBLACK rule, ALWAYS
;   the rest                     clear: one row of daylight under the last
;                                file row, one between the chevrons and the
;                                rule, one under the rule before the text
;
; THE CHEVRONS ARE ABOVE THE RULE AND THAT IS THE POINT. A soft band UNDER a
; hard one reads as trim - decoration belonging to the boundary - where the
; same band ABOVE it is the last thing in the LIST, which is what "the list
; carries on past here" has to be a statement about. The first version had
; them the other way round and dithered rather than shaped, and it read as a
; second, fainter rule.
;
; AND THEY POINT. A 50% dither says "soft edge" and nothing about WHICH WAY,
; which is why it read as decoration; a chevron is the one thing at this size
; that can carry a direction. It is an 8x3 tile holding a 6-wide V, so the two
; blank columns give every mark 2px of daylight and the row reads as MARKS -
; the first cut ran the arms to both edges and tiled into a continuous zigzag,
; and a wavy line is still a line. It costs ONE drawing call at any width
; because gfx_fill_pat tiles it (SPEC.md 5). Black on white on every adapter:
; the pattern primitive writes colours 0 and 15 only, so unlike a grey there
; is nothing here for SPEC.md 39.4's reduction to do.
;
; THEY STOP AT THE SCROLL BAR, and the rule does not. The rule is the whole
; content's bottom edge and the bar stands on it; the chevrons are a statement
; about the LIST, so they end where the list ends - run on and they fill the
; bar's own column between its foot and the rule, which reads as a gap in the
; bar and says "there is more scroll bar".
;
; THE TILE HAS TO BE ROTATED and the rotation is a pointer add. gfx_fill_pat
; is SCREEN-aligned - row y takes [gfx_pat][y & 7] - which is correct for a
; dither, whose phase must not depend on the caller, and wrong for a shape:
; taken raw the V's three rows arrive in whatever rotation the window's y
; happens to impose, which is a V, a sideways nothing, or an upward chevron
; depending where the window was dragged to. But [gfx_pat] is a POINTER and
; the primitive copies the eight bytes it names before indexing the copy, so
; fm_chevtab holds the tile TWICE and starting k bytes in rotates it by -k.
;
; TWO FILLS, whatever the state: the chevron band is drawn white when there is
; nothing below, because "the list ends here" has to be put on the glass - the
; position before it may have left chevrons there. Only four of the seven rows
; ever take ink, so the other three need no erase from anyone. ~1.5ms at
; PERFORMANCE.md Part 2's per-call floor, and it is on the paths that CHANGE
; the answer and no others: fm_draw_rows (so fm_repaint and fm_rows_only get
; it) and fm_scrollpaint. A selection move changes no scroll and draws none of
; this.
; -----------------------------------------------------------------------------
fm_more_mark:
    call kentc_bp               ; (BP too: the chevrons go through cw_mem_disp)
    call fm_cxrgt
    jg .out                     ; degenerate content: nothing to draw into

    mov bx, [fm_cy]
    add bx, [fm_listb]
    mov si, bx                  ; SI = the band's top, absolute

    add bx, FM_EDGE_RUL         ; --- the rule, always
    mov dx, bx
    mov byte [gfx_color], CBLACK
    call ct_cw_gfx_fill

    ; --- and the chevrons above it, on WHOLE tiles and CLEAR OF THE BAR.
    ; The rule is the whole content's bottom edge and the bar stands on it;
    ; the chevrons are about the LIST, so they stop where the list does. Run
    ; on and the band fills the bar's own column between the bar's foot and
    ; the rule, which reads as a gap in the bar - and says "more scroll bar".
    ; Both ends round to the tile grid, which is ABSOLUTE: gfx_fill_pat maps
    ; its byte onto framebuffer bytes, so a tile boundary is a multiple of 8
    ; on the screen and not an offset from [fm_cx]. Whole tiles at both ends
    ; either way, which matters now that a mark has edges of its own - a
    ; truncated one is a stray tick rather than a texture running out.
    call fm_tiles               ; AX = x1 OUT to a tile boundary, CX = the
    jg .out                     ; bar's leftmost column back to one, less 1                     ; not one whole tile fits: nothing has ever
                                ; been drawn in these columns, so there is
                                ; nothing stale to erase either

    lea bx, [si+FM_EDGE_CHV]
    lea dx, [si+FM_EDGE_CHV+2]  ; three rows
    mov si, [fm_lscr]           ; anything below the fold?
    add si, [fm_fit]
    cmp si, [fm_total]
    jb .chev
    call fm_wfill               ; no: and it is DRAWN, not skipped
    jmp short .out
.chev:
    mov si, bx                  ; the tile, rotated to this band's own top row
    neg si                      ; by starting gfx_fill_pat's copy (-y0 & 7)
    and si, 7                   ; bytes into the doubled table (SI is free:
    add si, fm_chevtab          ; its fold test is spent, and the ladder
    mov [gfx_pat], si           ; gives it back)
    mov bp, gfx_fill_pat        ; cw_mem_disp's `call bp`, through the
    call ct_cw_mem_disp         ; .cold door (vsp1 r2-big, -2)
.out:
    jmp kretc_bp

; -----------------------------------------------------------------------------
; fm_2line - does this editor mode put a line UP IN THE ROW AREA? (22.20.1)
; in:  AL = an FS_EDIT mode
; out: CF = 1 if it draws a first line above the status line. AL IS SPENT -
;      4..7 is one range, so one unsigned compare answers it and the mode is
;      what pays. Both callers overwrite AL on the next instruction
;
; ONE description, because two things have to agree about it and they are in
; different routines: fm_draw_status, which draws that line, and
; fm_status_only, which must refuse to be the one that puts it up or takes it
; down. Modes 4 (replace), 5 (format) and 6 (disk swap) are the two-line ones;
; 1, 2 and 3 are prompts that fit the status line itself.
; -----------------------------------------------------------------------------
fm_2line:
    sub al, 4                   ; 4..7: replace, format, the module swap and
    cmp al, 4                   ; the clone (SPEC.md 22.21.1). 0 -> 0xFC and
    ret                         ; 8 -> 4 both leave CF=0; 4 -> 0 and 7 -> 3
                                ; both leave CF=1

; -----------------------------------------------------------------------------
; fm_draw_lrows - the list rows [fm_rlo, fm_rhi), and nothing around them
; in:  fm_layout already run; the band under those rows already erased; lock
;      held
; out: nothing
; clobbers: AX, BX, CX, DX, SI, DI, BP
;
; The range is an argument because a scroll draws only the rows the blit
; EXPOSED (SPEC.md 22.11), and the full painter draws 0..fm_shown. One loop
; for both, so the two cannot disagree about what a row looks like.
; -----------------------------------------------------------------------------
fm_draw_lrows:
    mov di, [fm_rlo]
.next:
    cmp di, [fm_rhi]
    jae .out

; -----------------------------------------------------------------------------
; ONE LIST ROW: its icon, its name and its size - DI = the visible row index
; (below fm_shown), the row's band already erased. It was fm_draw_lrow, called
; from this loop alone; written here (kernel size pass 18, -6, and a call, a
; ret and a DI bank fewer a row): nothing below writes DI but the size
; column's own bank round fm_szfig_x - fm_draw_icon16, fm_stage_name, the two
; font calls and fm_pen8_di all keep it - so the loop's counter needs no
; second bank. AX, BX, CX, DX, SI and BP are spent
; -----------------------------------------------------------------------------
    mov ax, FM_ROW_H            ; BP = row band top (absolute)
    mul di
    call fm_rowy
    mov bp, ax
    call fm_pen8_di             ; AX = directory index, which neither call
                                ; below disturbs (fm_draw_icon16 banks it);
                                ; 16x16 icon at x=8, row top
                                ; 8, NOT 4, and NOT because it is a text pen:
                                ; an icon is a blit and ico_pass shifts it to
                                ; wherever it is asked for. Two other things
                                ; pay for it. ico_pass lands each 16-pixel row
                                ; in a THREE-byte window at a shift of x & 7,
                                ; and at shift 0 that third byte is always
                                ; zero and skipped - so an aligned icon is two
                                ; latched read-modify-writes a row instead of
                                ; three, twice over (the mask pass and the
                                ; data pass). And it RETIRES fm_scrollpaint's
                                ; left strip: that band rounds INWARD by at
                                ; most 7px, so an icon 8px in cannot be cut by
                                ; it at any window position. The visible price
                                ; is the gap to the name at +24 closing to 16
    mov dx, bp
    call fm_draw_icon16
    call fm_stage_name          ; fm_name + [fm_fsize]

    ; --- the name, an OPAQUE run (SPEC.md 22.11.3) -----------------------
    ; It is truncated to the live budget, as it always was, and NOT padded out
    ; to it: the row is FM_ROW_H = 16 px and a glyph is 8, so a run can never
    ; be this band's erase however wide it is made. The caller's one fill is,
    ; and stays.
    mov bx, [fm_nch]            ; truncate the name to the live budget
    cmp bx, 16
    jae .lname
    mov byte [fm_name+bx], 0
.lname:
    add bp, 4                   ; text y: row top + 4 centers 8px glyphs
    mov cx, [fm_cx]
    add cx, 32                  ; 32, not 24: BOTH are multiples of 8, so this
    mov dx, bp                  ; is not about alignment - it is the 16px icon
    mov si, fm_name             ; at +8 ending exactly here. At +24 the name's
    call fm_brun                ; first letter touched the icon (ARTFUL.O88's
                                ; A against the app diamond), which is a
                                ; visible regression and not one a size report
                                ; or a byte-identity diff can see. 8px of
                                ; daylight now, where +4/+24 gave 4; the
                                ; budget above moved to pay for it

    cmp word [fm_ftype], 2      ; a folder and the parent link have no
    jae .lnosize                ; meaningful size (19), and a column of
                                ; zeroes would only read as one
    mov ax, [fm_fsize]
    mov dx, [fm_fsizeh]
    push di
    mov di, fm_numbuf
%ifdef OS88_BIGVOL
    call fm_szfig_x             ; bytes, K past 10KB, M past 10MB (22.7.1)
%else
    call fm_ultoa_x             ; the full dword: BEVERLY.MOD is 116,085
%endif                          ; bytes, not 65,535
    pop di
    mov si, fm_numbuf
    call ct_font_width         ; AX = string width, px
    mov cx, [fm_rgt]            ; right-align ending at cw-22 (clear of
    sub cx, 20                  ; the scroll bar, SPEC.md 22)
    sub cx, ax
    mov dx, bp
    call fm_brun                ; opaque, like the name beside it: the
                                ; ground is the band the caller filled
.lnosize:
    inc di
    jmp short .next
.out:
    ret


; -----------------------------------------------------------------------------
; fm_sel_bar - XOR the selection highlight for ONE directory index
; in:  AX = directory index, 0xFFFF = none; fm_layout already run for the
;      acting window; gfx lock held
; out: nothing (all registers preserved)
;
; Draws nothing when the index names no entry, or is scrolled out of the row
; area, or there is no row area at all - so a caller may hand it a selection
; it has not range-checked, which both of them do.
;
; XOR is what makes SPEC.md 22.2's two-band selection change possible: the
; same call that puts the highlight up takes it back down, so a click that
; moves the selection costs two inverted bands instead of a white fill and
; every row, icon, name, size, button and the scroll bar. Factored out of
; fm_draw_core rather than written twice for the same reason fm_hit was -
; the painter and the click path cannot be allowed to disagree about which
; pixels a selected entry owns, or a "take it down" would leave a fringe.
;
; Correct only because W_ONCLICK fires on the FRONTMOST window alone (SPEC.md
; 13): nothing is on top of it, so what is on screen inside its content is
; exactly what the last paint put there, XOR included. A clip region is never
; armed here and none is needed - and the granularity rule (11.3) does not
; apply either way, because an inversion erases nothing to draw back.
; -----------------------------------------------------------------------------
fm_lsel_bar:                    ; ...the band of [fm_lsel], the mirror's own
%ifdef FM_MSEL
    push di                     ; ...OR, with a multi-selection up, every band
    call fm_manyvp              ; of it (SPEC.md 22.27): the three callers -
                                ; the painter, the scroll's lift and its relay
    jz .one                     ; - each mean "the whole selection"
    call fm_mdraw               ; (with DI = [fm_vp], fm_manyvp's: NOT written
    pop di                      ; in here - the walk needs that DI and the
    ret                         ; caller's DI is banked under the ladder it
                                ; would push, so in line it cost a reload)
.one:
    pop di
%endif
    mov ax, [fm_lsel]           ; selection - five callers' first line (AX
fm_sel_bar:                     ; comes back holding it)
    call kentc_di
    cmp ax, [fm_lnf]            ; 0xFFFF (none) also fails this
    jae .out
    xor dx, dx                  ; AX = grid row, DX = column - in BOTH views:
    div word [fm_cols]          ; the list's cols is 1, so its row is the
    mov cx, dx                  ; index and its column 0 (cols >= 1 per
    sub ax, [fm_lscr]           ; fm_layout, so this cannot divide by zero)
    js .out
    cmp ax, [fm_fit]            ; fit = 0 (no row area) lands here too, and
    jae .out                    ; fit bounds shown, so it is the same test
    call fm_isicon
    jne .icon
                                ; list: the whole row band, x 0 .. cw-16
    mov cx, FM_ROW_H
    mul cx
    call fm_rowy
    mov bx, ax                  ; y1 = row band top
    lea dx, [bx+FM_ROW_H-1]     ; y2
    call fm_cxrgt
    sub cx, 15
    jmp short .xf               ; the icon arm's call (kernel size pass 21)

.icon:
    call fm_cellxy              ; the painter's own cell arithmetic
    mov bx, ax                  ; y1 = cell top
    lea dx, [bx+FMI_CELL_H-1]
    mov ax, [fm_cellx]
    mov cx, ax
    add cx, FMI_CELL_W - 1
.xf:
    call ct_cw_gfx_xor_fill
.out:
    jmp kretc_di

%ifdef FM_MSEL
; =============================================================================
; THE MULTI-SELECTION (SPEC.md 22.27) - kern_big's, `make MSELOFF=1` takes it
; out. FS_MSEL is a bitmap over directory indices and is EMPTY while the
; selection is the single FS_SEL it always was, so every single-selection path
; runs exactly as it did; a gesture that wants more than one entry ENTERS the
; bitmap (fm_menter) and from then on the bitmap is the whole selection and
; FS_SEL only the focus. Every change is drawn as a DIFF - fm_mset inverts the
; band of each index whose bit changes and no other - so nothing that stays
; selected is drawn twice (PERFORMANCE.md rule 2). Every routine here takes
; DI = the window's state block with the layout current, and preserves every
; register it does not name.
; =============================================================================

; fm_mbit - AX = an index -> BX = the ADDRESS of its byte in DI's FS_MSEL (so
; every user is a two-byte `[bx]` form), CH = its bit. CL clobbered. fm_misin
; is its question - ZF = 0 when AX is in DI's set - for
; an AX the caller has ALREADY bounded by FS_N; CX clobbered
fm_misin:
    push bx
    call fm_mbit
    xor cl, cl
    call fm_mdiff
    pop bx
    ret
; THE BITMAP IS IN THE LISTING CLAIM (SPEC.md 22.6.4): FM_MSELB bytes at
; offset 0 of DI's FS_VSEG, so BX is an offset THERE and every touch is the
; two routines below, each lending DS for one instruction - DS and not ES,
; because DS is the default and the override byte goes (kernel size pass 18;
; an ISR loads its own DS, CLAUDE.md's register discipline). An index bounded
; by FS_N implies the claim: a window with none had a quiet mount and FS_N 0
fm_mbit:
    mov bx, ax
    mov cl, 3
    shr bx, cl
    mov cl, 7                   ; (a byte shorter than mov cl, al / and cl, 7)
    and cl, al
    mov ch, 1
    shl ch, cl
    ret
; fm_mdiff - CL ^= the bitmap's byte BX, then CL &= CH: ZF = 1 when bit CH
; of that byte is what CL said it should be
fm_mdiff:
    push ds
    mov ds, [di+FS_VSEG]        ; (read through the kernel's DS, then lent)
    xor cl, [bx]
    pop ds
    and cl, ch
    ret
; fm_mflip - AX's bit flipped (BX, CX clobbered): fm_mbit and the `xor`, the
; shape fm_onclick_x's Ctrl+click and fm_menter both spelt out (kernel size
; pass 18). fm_mxor - the bitmap's byte BX ^= CL; every register and flag but
; those the `xor` writes preserved
fm_mflip:
    call fm_mbit
    mov cl, ch
fm_mxor:
    push ds
    mov ds, [di+FS_VSEG]
    xor [bx], cl
    pop ds
    ret

; fm_many - ZF = 1 when DI's bitmap is EMPTY (the single selection rules),
; and when DI has no claim to hold one. fm_manyvp loads DI = [fm_vp] first,
; for the three callers that had it inline. fm_mzero - DI's bitmap emptied
; WITHOUT drawing, for a caller whose window is repainted anyway (fmv_store)
; or whose bands are already right (fm_mone). One body, and BL picks the
; string op
fm_mzero:
    push bx
    mov bl, 0FFh
    jmp short fm_many.go
fm_manyvp:
    mov di, [fm_vp]
fm_many:
    push bx
    mov bl, 0
.go:
    push ax
    push cx
    push di
    push es
    xor ax, ax
    cmp [di+FS_VSEG], ax
    je .out                     ; no claim: no set (ZF = 1)
    mov es, [di+FS_VSEG]
    mov di, ax                  ; ES:DI = the bitmap, AX = 0
    mov cx, FM_MSELB/2
    cld
    or bl, bl
    jnz .zero
    repe scasw                  ; ZF = 1: all zero
    jmp short .out
.zero:
    rep stosw                   ; (ZF from `or bl, bl`: the caller of
.out:                           ; fm_mzero reads none)
    pop es
    pop di
    pop cx
    pop ax
    pop bx
    ret

; fm_mset - MAKE DI's selection the run of indices AX..DX, AX <= DX (an end
; past the listing is simply not reached, so 0FFFFh..0FFFFh is the empty
; run), inverting the band of every index whose bit CHANGES and no other -
; every target a gesture has is one run. AX > DX is fm_mdraw's: no index is
; in it, so every band of the set is drawn, and the bits are LEFT ALONE -
; which is what fm_lsel_bar wants. fm_mset ENTERS the bitmap first (fm_menter:
; a single selection becomes its first bit), so a caller with one entry up
; needs no call of its own; .nm is the entry that skips it. All registers
; preserved
fm_mdraw:
    call kentc_di               ; KENT: push ax..di (a gesture's, never a
    mov ax, 0FFFFh              ; pixel's: kernel size pass 11) - and
    xor dx, dx                  ; 0FFFFh..0: no run, and draw only
    jmp short fm_mset.go
fm_mset:
    call fm_menter              ; FROM a single selection: fm_mone's three
.nm:                            ; callers enter here, fm_mto (which entered
    call kentc_di               ; already, and must not again - with nothing
.go:                            ; selected that would put back the 0FFh
                                ; anchor it has just replaced) at .nm
    xchg ax, si                 ; SI..DX = the run
    xor ax, ax
.l:
    cmp ax, [di+FS_N]
    jae fm_sel_bar.out          ; its `jmp kretc_di`, in reach (pass 16)
    call fm_mbit
    xor cl, cl                  ; CL = AX's bit in the TARGET...
    cmp ax, si
    jb .t
    cmp ax, dx
    ja .t
    mov cl, ch
.t:
    call fm_mdiff               ; ...against its bit in the set
    jz .n
    call fm_sel_bar             ; range- and visibility-checked by itself
    cmp si, dx
    ja .n                       ; fm_mdraw's
    call fm_mxor
.n:
    inc ax
    jmp short .l

fm_menter:
; fm_menter - enter the bitmap from a single selection: the focus becomes its
; first bit - its band is already on the glass, so nothing is drawn - and the
; Shift anchor. A no-op once a set is up
    call fm_many
    jnz .out
    push ax
    push bx
    push cx
    mov ax, [di+FS_SEL]
    mov [fm_anch], ax
    inc ax                      ; 0FFFFh: nothing selected, no bit
    jz .none
    dec ax
    call fm_mflip               ; (the set is empty: XOR is OR)
.none:
    pop cx
    pop bx
    pop ax
.out:
    ret

; fm_mone - COLLAPSE the selection - a set, or one entry, which fm_mset enters
; first - to the single entry AX (0FFFFh: to nothing): the bands that go are
; inverted, AX's stays or comes on, and the window is single again with
; FS_SEL = AX - exactly what a plain click leaves. AX preserved
fm_mone:
    push dx
    mov dx, ax
    call fm_mset                ; {AX}, or {} past the listing...
    call fm_mzero               ; ...and single again
    pop dx
    jmp short fm_mfocus.set

; fm_mto - the selection becomes the run from the Shift anchor to DX (with no
; anchor, DX alone, which becomes it), drawn as the bands that CHANGE, and DX
; is the focus. Shift+click, Shift+arrows and the drag select are all this;
; .run takes the run in AX..DX itself, either order (Ctrl+A). AX = the focus
fm_mto:
    call fm_menter              ; (from one entry: it is the first bit, and
    mov ax, [fm_anch]           ; the anchor). A WORD, both of them: a listing
    cmp ax, [di+FS_N]           ; runs to 1,024 entries (SPEC.md 22.6.4), and
    jb .a                       ; the byte this was read past 64 and the `cbw`
    mov ax, dx                  ; it ended in made every index from 128 up a
    mov [fm_anch], ax           ; negative one
.a:
.run:
    push dx                     ; the focus
    cmp ax, dx
    jbe .o
    xchg ax, dx
.o:
    call fm_mset.nm
    pop ax                      ; ...and on into fm_mfocus

; fm_mfocus - AX = the new focus; an EMPTIED set leaves nothing selected,
; because an empty bitmap means FS_SEL IS the selection, and that row's band
; is off (SPEC.md 22.27). AX clobbered
fm_mfocus:
    call fm_many
    jnz .set
    mov ax, 0FFFFh
.set:
    mov [di+FS_SEL], ax
    mov [fm_lsel], ax
    ret

%endif                          ; (FM_MSEL, reopened below: fm_mods is the
                                ; Alt-drop's too, SPEC.md 26.10.4, so a build
%if %isdef(FM_MSEL) || %isdef(OS88_SHORTCUTS) ; with links and no multi-select
; fm_mods - the BIOS's shift state (0040:0017): AL bit 3 = Alt (an Alt-drop
; makes a LINK, SPEC.md 26.10.4), bit 2 = Ctrl, bits 0-1 = Shift, and nothing
; else; AH = 0. A Standard File chooser picks ONE file, so
; in its block (DI) no modifier is seen at all - the zero that addresses the
; BIOS's segment is its answer
fm_mods:
    xor ax, ax
    cmp di, [fdlg_blk]
    je .k
    push ds
%ifdef KERN_MEGA
    MEGA_SEG0 ds                  ; segment 0 is the NULL selector
%else
    mov ds, ax
%endif
    mov al, [0x417]
    pop ds
    and al, 0x0F
.k:
    ret
%endif                          ; - MSELOFF=1 - still has it)
%ifdef FM_MSEL

; fm_mwalk - call BX for every entry of DI's set but '..' (19.5), with AX =
; its index and fm_onam / [fm_odir] / [fm_ftype] staged out of THIS window's
; cache. Stops at the first CF = 1 and answers it, with the callee's AX; CF =
; 0 when the walk ends. The callee may clobber AX, CX and SI. Copy's list,
; Delete's count and Delete itself are its three callees
fm_mwalk:
    xor ax, ax
.l:
    cmp ax, [di+FS_N]
    jae .out
    push ax
    call fm_misin
    jz .n
    call fm_stage_onam
    cmp word [fm_ftype], 3
    je .n
    call bx
    jc .stop
.n:
    pop ax
    inc ax
    jmp short .l
.stop:
    pop cx
.out:
    ret

fm_mw_cnt:                      ; Delete's count: DX += 2 an entry, bit 0 =
    add dx, 2                   ; a folder among them (the line's '+contents';
    or dl, [fm_odir]            ; [fm_odir] is 0 or 1). `or` clears CF
    ret

fm_mw_del:                      ; Delete itself, by NAME
    mov si, fm_onam
    cmp byte [fm_odir], 0
    je .file
    jmp dskw_rmtree             ; a folder AND everything under it (18.6)
.file:
    jmp dskw_delete_x


%endif

; -----------------------------------------------------------------------------
; fm_status_only - repaint one Disk window's status line and NOTHING else
; in:  SI = window ptr; gfx lock held (a clip region may be armed)
; out: CF = 0 drawn; CF = 1 refused (a content rect with nothing in it) - the
;      caller must fall back to a whole repaint. All registers preserved.
;
; Arming an editor prompt or retiring one changes exactly one line of text,
; and it used to cost a full fm_repaint: a white fill of the whole content
; plus every row, every icon, the header and the buttons, to correct eight
; pixel rows.
;
; It was WRITTEN for the loader round trip - 'Loading...' on when a load was
; posted and off when it finished - and that round trip no longer exists
; (SPEC.md 22.17): posting a load draws nothing now. The prompts had always
; been the other caller, which is why the routine outlived the reason it was
; built for.
;
; IT USED TO REFUSE UNDER A CUT CLIP REGION and that refusal is gone (SPEC.md
; 22.13.1), because the pair that needed it is gone: fm_stat_line is one
; OPAQUE font_run now, so the erase and the letter are one decision per cell
; and cannot disagree about which rows they cover. The refusal cost the whole
; window every time - and the case it fired in was precisely the one where
; something had just been raised over this window, which is where files_poster
; ran. Reported from the field as a Disk window redrawing in full behind
; every app launched out of it. Its caller is retired and this is KEPT: the
; opaque run is also what stops the line flashing (SPEC.md 6.1), which is owed
; to every prompt this window puts up.
;
; The band fill went with it. The run's own padding is the erase (SPEC.md 6.1),
; and it is the only thing that ever writes in these rows: the scroll bar stops
; at fm_listb, two rows above, and the selection bands stop with it.
; -----------------------------------------------------------------------------
fm_status_owed:                 ; fm_status_only, but only when this click or
    cmp byte [fm_statowed], 0   ; keystroke retired a verdict - the test four
    jne fm_status_only          ; callers made in ten bytes each. Not owed:
    ret                         ; CF = 0, `cmp` against 0 never borrows
fm_status_only:
    call kentc_di               ; KENT: push ax..di






    call fm_slayout             ; fm_cx/fm_cy/fm_cw/fm_rgt/fm_staty, and the
                                ; fm_l* snapshot fm_draw_status reads

    ; A TWO-LINE PROMPT IS NOT A STATUS-LINE CHANGE (SPEC.md 22.20.1). Its
    ; first line is drawn UP IN THE ROW AREA, and this routine draws the
    ; status line and nothing else - so it can neither put one there nor take
    ; one away, and there is no partial answer to give: refusing hands the
    ; caller the whole repaint, which is the only thing that can erase it.
    ; Both edges, because the second is the one that was missing - Escape had
    ; its own fallback (docs/FIELD-NOTES.md 17.1) and clicking away did not,
    ; so a format question stayed on the row above for the rest of the
    ; session.
    cmp byte [fm_l2up], 0
    jne .refuse                 ; one is on the glass...
    mov al, [fm_ledit]
    call fm_2line
    jc .refuse                  ; ...or one is about to be

    call fm_cxrgt
    jg .refuse                  ; degenerate content: nothing to draw into

    call fm_draw_status
    mov bx, si                  ; the padded run above reaches into the GROW
    KDOOR wm_grow_paint              ; BOX's rows at the bottom-right corner -
                                ; so the line ate part of it and nothing put
                                ; it back until the next full repaint.
                                ; fm_repaint has always done this after its own
                                ; fill; the cheap path had not, and every
                                ; status-line-only draw - a New Folder prompt,
                                ; a Rename - left the box a
                                ; broken glyph (SPEC.md 22.13). The band fill
                                ; is gone (22.13.1) and this is not: an opaque
                                ; run ends 6px short of fm_rgt and the box
                                ; starts 14 short, so it still overlaps
    CLC_OR_STC .refuse          ; (kernel size pass 15: every caller reads CF)
.out:
    jmp kretc_di

; =============================================================================
; Scrolling (SPEC.md 22.11)
;
; Every one of the eight ways to scroll a Disk window - the two arrow cells,
; the two halves of the track, and Up/Down/PgUp/PgDn - used to end in
; fm_repaint: a white fill of the whole content and then every pixel of it
; back again. That is a header, two framed buttons, a whole scroll bar and a
; status line redrawn to move a list, and on a 4.77MHz machine it is the
; content going blank and filling in a piece at a time. None of those four
; things can change when the view scrolls.
;
; What DOES change is the rows - and mostly they only MOVE. Scrolling by d
; rows leaves fit-d of them showing exactly the same names at a different y,
; which is what gfx_scroll (SPEC.md 5.5) moves in one blit, so a click on the
; down arrow letters ONE row instead of ten. Three tiers, cheapest first:
;
;   fm_scrollpaint  the list view moving by less than a windowful: one blit,
;                   the rows it exposed, the two selection bands and the
;                   thumb. Nothing else on the window is touched at all.
;   .rows (here)    the icon grid, and any jump longer than the view: the row
;                   band is erased and redrawn, and the header, the buttons
;                   and the status line are still left alone.
;   fm_repaint      the fallback, when a clip region cuts the band - SPEC.md
;                   11.3's granularity rule, exactly as fm_status_only takes
;                   it: a fill clips per pixel and a glyph per whole cell, so
;                   a cut band would come back BLANK rather than stale.
;
; And a scroll that hits an end stop now draws nothing whatever, where it
; used to repaint the window to show the same pixels.
; =============================================================================

; -----------------------------------------------------------------------------
; fm_scroll_by - move one Disk window's view by a signed number of rows
; in:  SI = window ptr, AX = signed row delta; fm_layout has run for this
;      window; gfx lock held
; out: CF = 0 the screen is current; CF = 1 the caller must fm_repaint.
;      All registers preserved.
;
; The ONE entry the eight scroll paths share, so the clamp, the tier choice
; and the write-back cannot drift apart between the mouse and the keyboard.
; fm_clamp_scroll is still the only place the mirror reaches the state block;
; what this adds is the delta the clamp ACTUALLY took, which is what the
; drawing below is a function of - a PgDn two rows from the end moves two.
; -----------------------------------------------------------------------------
fm_scroll_by:
    call kentc_bp               ; KENT: push ax..bp



                                ; the two tiers below clobber freely and bank
                                ; nothing: this is their only caller, so one
                                ; prologue serves both (they are 14 bytes of
                                ; .cold apiece otherwise, and the budget is
                                ; measured in 512-byte rungs)
    mov bx, [fm_lscr]           ; where the SCREEN stands
    add [fm_lscr], ax
    call fm_clamp_scroll        ; ...and where the window now does
    mov ax, [fm_lscr]
    sub ax, bx
    mov [fm_sdlt], ax
    jz .same                    ; an end stop: not one pixel changes, where
                                ; this used to repaint the window whole
    cmp byte [fm_l2up], 0       ; a two-line prompt's first line is up in the
    jne .no                     ; ROW AREA (SPEC.md 22.20.1): the blit would
                                ; carry it down the window and fm_rows_only
                                ; would erase it without redrawing the status
                                ; line under it. The scroll still HAPPENED -
                                ; it is committed above - and the caller's
                                ; repaint is what puts it on screen
    call fm_isicon
    jne .rows                   ; the grid is 22.11.2's exception
    cwd                         ; |d|, the branchless way
    xor ax, dx
    sub ax, dx
    cmp ax, [fm_fit]
    jae .rows                   ; a jump of a windowful or more: every row is
                                ; new, so there is nothing for a blit to move.
                                ; fm_fit = 0 - no row area at all - lands here
                                ; too, and fm_rows_only draws nothing for it,
                                ; so it needs no test of its own
    call fm_scrollpaint
    jnc .done
.rows:
    ; THE MIDDLE TIER - erase and redraw the row band, and NOTHING around it.
    ; It was fm_rows_only, written here at its one call (kernel size pass 17:
    ; its call, the `jmp` after it and its own two exits went, the exits
    ; being this routine's .same and .no).
    ;
    ; It is fm_status_only's shape at the other end of the window: one rect,
    ; tested WHOLE against any armed clip region (SPEC.md 11.3) because the
    ; erase clips per pixel and the glyphs per cell, then filled and redrawn.
    ; What it saves over fm_repaint is the header, both buttons and the status
    ; line - about thirty glyph cells, and the flash of the whole content
    ; going white to move a list. CF = 1 is a refusal: the caller repaints.
    ;
    ; It does NOT re-run fm_layout: fm_clamp_scroll has just written the
    ; mirror every one of these reads, and re-deriving the rest from an
    ; unchanged window record would answer with what is already there. Same
    ; contract as fm_draw_rows, fm_sel_bar and fm_thumb.
    cmp word [fm_fit], 0
    je .same                    ; no row area: a scroll shows nowhere

    mov bx, [fm_cy]             ; the row band: full content width (the bar
    add bx, FM_ROW_Y0           ; is inside it and is redrawn with it), from
    lea dx, [bx-FM_ROW_Y0-1]    ; the header's bottom to the status line's top
    add dx, [fm_listb]          ; (fm_cy + fm_listb - 1, off the BX just made:
                                ; a `lea` where a load and a `dec` were, -2
                                ; and faster - kernel size pass 21; the flags
                                ; are fm_cxrgt's compare's next)
    call fm_cxrgt
    jg .no                      ; degenerate content: nothing to draw into.
                                ; The y span needs no test of its own - fit
                                ; >= 1 puts fm_listb a row or more below 22
    call ct_cw_wm_clip_test
    jc .no

    sub cx, FM_SB_W             ; THE BAR IS NOT ERASED (kernel hot-paths pass
    call fm_wfill               ; 1): the band stops left of it, exactly as
    call fm_draw_rcore          ; fm_scrollpaint's exposed rows do, and its
    call fm_scrollpaint.thumb   ; tail moves the THUMB, draws the edge and puts
    jmp short .same             ; the selection back on. A scroll changes no
                                ; total and no fit, so the frame, the rules,
                                ; the arrows and the track it did not cover
                                ; are already right: 3 calls for the bar where
                                ; os88ui_sbar was 16. Every way in here left
                                ; the bar as the OLD position drew it -
                                ; fm_scrollpaint refuses before it touches the
                                ; bar - which is os88ui_sbmove's contract
.no:
    stc
    SKIPAL1                     ; mov al, imm8 over the clc: no flag written,
.same:                          ; AL back at kretc_bp (kernel size pass 15)
    clc
.done:
    jmp kretc_bp
                                ; answer

; -----------------------------------------------------------------------------
; fm_scrollpaint - move the list view with one blit (SPEC.md 22.11.1)
; in:  fm_layout run and [fm_lscr] ALREADY the new position; [fm_sdlt] = the
;      signed row delta taken, non-zero and smaller than [fm_fit]; gfx lock
;      held
; out: CF = 0 drawn; CF = 1 refused - the caller falls back
; clobbers: AX, BX, CX, DX, SI, DI, BP (fm_scroll_by banked them)
;
; gfx_scroll wants byte columns, so the span is rounded INWARD at both ends,
; which is the opposite of what Note Pad does (SPEC.md 27.7.2) and for a
; reason: NP_MARGIN is 8 there, so rounding a text band's x1 DOWN still lands
; inside the content, while rounding a Disk window's down would take the blit
; onto the frame and past it onto whatever is to the left. Rounding in leaves
; two strips this cannot move, and each is answered rather than paid for:
;
;   left, up to 7px:  white margin, and NOTHING ELSE. The icon is 8px in
;                     (fm_draw_lrow), and inward rounding moves x1 by at most
;                     7, so the strip cannot reach it at any window position -
;                     which is why 22.11.1's strip pass, written when the icon
;                     was at +4 and firing on three window positions in eight,
;                     is now unreachable. It is KEPT rather than deleted
;                     because it is four instructions of test that state the
;                     invariant, and moving the icon back would need it.
;                     SPEC.md 11.94.1's alignment default is the other half:
;                     with the content origin on a multiple of 8, x1 == fm_cx
;                     and the strip is empty as well as harmless. The residue
;                     is wm_snap_ax's one refusal - a window DRAGGED to x=0 at
;                     the full screen width - where x1 is fm_cx+7 and those
;                     seven columns are margin. A MAXIMIZED window is not that
;                     case: SPEC.md 11.95.2 drops its left border, so its
;                     content starts at W_X = 0 and is aligned outright.
;   right, up to 7px: always white. The span stops LEFT of the scroll bar, so
;                     the bar's frame, rules and arrows are never disturbed
;                     and only the thumb is redrawn; and a list row's size
;                     column ends at rgt-21, clear of everything the rounding
;                     can leave behind.
;
; The selection is the one thing that spans both strips - its band runs the
; full row width - so it comes OFF before the blit and back ON after, at the
; new row. That is SPEC.md 22.2's two-band move with the blit in the middle,
; and it needs no fixing up because XOR is its own inverse.
; -----------------------------------------------------------------------------
fm_scrollpaint:
    ; --- the band the blit may move ---
    call fm_tiles               ; x1, IN to a byte column, and x2, stopping
    push cx                     ; short of the scroll bar's left column - the
    push ax                     ; more-mark's band exactly - ON THE STACK for
                                ; the blit, with y2 in DX and y1 in BX
                                ; from here to it (kernel size pass 20: they
                                ; were three words of .bss). A window
                                ; too narrow to hold a whole byte column
                                ; needs no test of its own: it lands x1 > x2
                                ; or x2 off the screen, and gfx_scroll's own
                                ; contract refuses both
    mov ax, [fm_cy]
    add ax, FM_ROW_Y0
    mov [fm_by1], ax            ; (fm_row16's base, three calls)
    mov ax, [fm_fit]            ; whole rows only: a content height with a
    call fm_row16               ; remainder leaves a sliver below the last
    dec ax                      ; row that no row painter would ever erase
    xchg ax, dx                 ; DX = y2

    call fm_cxrgt               ; the whole band, tested against an armed
    mov bx, [fm_by1]            ; clip region (11.3) - the blit tests its own
                                ; rect, but the exposed rows below are wider
                                ; than it and are a fill plus glyphs. It,
                                ; fm_cxrgt and fm_lsel_bar keep BX and DX
    call ct_cw_wm_clip_test
    jc .refp

    ; --- the selection comes off where it is now ---
    mov ax, [fm_sdlt]
    sub [fm_lscr], ax           ; ...so fm_sel_bar sees the OLD scroll
    call fm_lsel_bar
    mov ax, [fm_sdlt]
    add [fm_lscr], ax

    ; --- and the rows move ---
    mov si, ax
    mov cl, 4
    shl si, cl                  ; SI = dy = d * FM_ROW_H, sign and all
    pop ax                      ; x1
    pop cx                      ; x2 (BX = y1 and DX = y2 still)
    mov bp, gfx_scroll          ; cw_mem_disp is `call bp / retf` and neither
    call ct_cw_mem_disp         ; touches the flags, so gfx_scroll's CF is
                                ; still its answer here (SPEC.md 2.6)
    jc .refj                    ; it refused: fm_repaint puts the selection
                                ; back with everything else

    ; --- which rows it exposed ---
    mov ax, [fm_sdlt]
    mov bx, [fm_fit]
    or ax, ax
    jl .expup
    mov [fm_rhi], bx            ; scrolled DOWN: the last d rows are new
    sub bx, ax
    mov [fm_rlo], bx
    jmp short .expfill
.refp:                          ; (the clip's refusal: the band's x1 and x2
    pop ax                      ; are still on the stack)
    pop ax
.refj:                          ; ...and the two refusals above take it
                                ; rather than a five-byte inverted pair - the
    ret                         ; refusal ITSELF, where a jump to it was
                                ; (both are `jc`, so CF = 1 here already and
                                ; the stc went - kernel size pass 15)
.expup:
    and word [fm_rlo], 0        ; scrolled UP: the first |d| are
    neg ax
    mov [fm_rhi], ax

    ; --- the columns the rounding put out of the blit's reach: NONE ---
    ; The strip pass that erased and re-iconed them is DELETED (kernel size
    ; pass 18, -70 with fm_draw_licon), having been dead since the icon inset
    ; went to 8: fm_tiles rounds fm_cx UP by at most 7, so fm_bx1 <= fm_cx + 7
    ; and its own test (`cmp [fm_bx1], fm_cx + 8 / jle`) could never fail
    ; (SPEC.md 22.11.1.1). An inset below 7 would need it back; the %if holds the
    ; line, and `git show` of this commit's parent has it whole
%if FM_PEN_X < 7
  %error "a row icon less than 7px in can be cut by fm_scrollpaint's inward rounding: restore the strip pass (SPEC.md 22.11.1.1)"
%endif
    ; --- and the rows it exposed, and only those ---
.expfill:
    mov ax, [fm_rlo]
    call fm_row16
    xchg ax, bx                 ; y1 = the first exposed row's top
    mov ax, [fm_rhi]
    call fm_row16
    dec ax
    xchg ax, dx                 ; y2 = the last one's bottom
    call fm_cxrgt
    sub cx, FM_SB_W             ; the column left of the bar
    call fm_wfill
    call fm_draw_lrows

.thumb:
    ; THE THUMB, and nothing else on the bar: the only part of it a scroll
    ; moves (it was fm_sb_thumb, written at its one call - kernel size pass
    ; 14: AX..DX are dead here, so its AX/BX bank goes too). The thumb's
    ; HEIGHT is fit*track/total, which no scroll changes - so a scroll
    ; TRANSLATES it, and the frame, the two rules, the two arrow glyphs and
    ; all of the track it did not cover are exactly where they were: three
    ; calls instead of the bar's sixteen. The new thumb is drawn BEFORE the
    ; strip it vacated is greyed, which is SPEC.md 42.7.1's ordering: for the
    ; width of one fill the thumb is briefly doubled, and a doubled thumb
    ; reads as movement where an absent one reads as a blink. A step too
    ; small to move it draws nothing at all.
    call fm_sbset               ; the block already holds the NEW scroll
    mov ax, [fm_lscr]
    sub ax, [fm_sdlt]           ; ...and this is where it was
    call os88ui_sbmove
    call fm_more_mark           ; ...the fringe, which a scroll is exactly what
                                ; changes - the blit band stops at fm_by2 and
                                ; the exposed-row fill at fm_listb-1, so these
                                ; two rows survive a scroll untouched and the
                                ; edge would go on claiming the position
                                ; before it
    call fm_lsel_bar            ; ...and the selection goes back on, at the
                                ; row it now sits in
    clc
    ret

; fm_row16 - AX = a list row -> its band's top, off [fm_by1] (fm_scrollpaint
; sets it); CL clobbered. Four of fm_scrollpaint's row edges and its strip's
; re-icon (FM_ROW_H is 16)
%if FM_ROW_H != 16
  %error "fm_row16 multiplies by FM_ROW_H with a shift of 4"
%endif
fm_row16:
    mov cl, 4
    shl ax, cl
    add ax, [fm_by1]
    ret


; -----------------------------------------------------------------------------
; fm_draw_status - stage and draw JUST the status line
; in:  fm_layout already run for the acting window; gfx lock held
; out: nothing (all registers preserved)
;
; Draws only - it does not erase first, because its usual caller
; (fm_draw_core) white-fills the whole content before it runs. The caller
; that needs an erase is fm_status_only, which does its own.
; -----------------------------------------------------------------------------
fm_draw_status:
    call kentc_di               ; KENT: push ax..di





    mov al, [fm_ledit]          ; ...and RECORD whether this paint leaves a
    push ax                     ; (the mode again, for the ladder below: a
                                ; push and a pop where a second load was -
                                ; kernel size pass 21, -1)
    call fm_2line               ; line up in the row area (SPEC.md 22.20.1).
    sbb al, al                  ; Here rather than at the three branches that
    neg al                      ; draw one, so a fourth two-line prompt is a
                                ; row in fm_2line and nothing else: CF -> 0/1
    mov [fm_l2up], al           ; the mirror, and the window's own byte
    mov bx, [fm_vp]             ; (BX = the window for .fs_st_space too:
    mov [bx+FS_2UP], al         ; nothing writes it before that `js`)
    ; --- status line at (6, staty): the precedence is binding (SPEC.md 22),
    ;     because both of these can be true at the same moment. There used to
    ;     be FIVE rungs and three of them were the wrong species. Two were
    ;     VERDICTS - the FERR_* of the last file operation and the LD_* of the
    ;     last load - which took the line until some later interaction retired
    ;     it; those are toasts now (SPEC.md 59.5), a verdict being a report
    ;     about what just happened, so it belongs to the moment rather than to
    ;     a window and goes away on its own. The third was 'Loading...', and it
    ;     went for the opposite reason (SPEC.md 22.17): SPEC.md 12.8's
    ;     file-activity widget reports the same read LIVE, in the menu bar, for
    ;     every reader in the machine - so this was the same fact said twice
    ;     and the worse of the two. What is left is what the line is FOR - one
    ;     thing being typed, and one that describes the folder. The header
    ;     buffer is free by now, so every branch stages into it and one
    ;     truncation serves them all.
    mov di, fm_hdrbuf
    pop ax                      ; 1. the input line, prompt and all - the
    cbw                         ;    editor IS the status line (SPEC.md 22).
    dec ax                      ; The modes are 0..FM_ESAVE, so AH = 0 and
    js .fs_st_space             ; the ladder is a COUNT-DOWN, a `dec` a rung
    mov si, fm_s_newfld         ; (`mov` writes no flag: mode 1's ZF)
    je .fs_st_prompt
    dec ax
    dec ax
    je .fs_st_del
    dec ax
    je .fs_st_rep
    dec ax
    je .fs_st_fmt
    dec ax
    je short .fs_st_swap        ; the disk-swap prompt (SPEC.md 2.8.5)
    dec ax
    je .fs_st_clone             ; the cloner's four (SPEC.md 22.21.1), all of
                                ; which the IMAGE composes: the ladder is
                                ; code and the strings are data, so this is
                                ; the half that can leave
    mov si, fm_s_saveas
    dec ax
%if FM_ESAVE != 8
  %error "fm_draw_status counts the modes down to FM_ESAVE = 8"
%endif
    je .fs_st_prompt            ; ...and what is left is mode 2:
    mov si, fm_s_renam          ; "Rename NAME to: NEW"
    call fm_scat_onam
    mov si, fm_s_rento
.fs_st_prompt:
    call fm_scat
    mov si, fm_ebuf
    jmp .fs_stat
.fs_st_rep:
    mov si, fm_s_reppr          ; line one: 'Replace NAME?', in the row area
    call fm_scat_onam           ; (a repaint redraws both, and the question
    mov si, fm_s_repq           ; is only up between two of them)
    call fm_scat                ; (which stores the NUL fm_staty2 draws to,
    call fm_staty2              ; and leaves SI on fm_s_repk, the string after
%if fm_s_repk - fm_s_repq != 2  ; it, which fm_staty2 keeps - kernel size
  %error "fm_draw_status's .fs_st_rep reads fm_s_repk as the string after fm_s_repq"
%endif                          ; pass 20) ...and line two, the answers, where
    jmp short .fs_stat          ; every other status line goes
    ; "Format A: as 720K?" over "Spc=size  Enter=yes  Esc=no" (SPEC.md 22.12),
    ; the replace question's own two-line shape. The SIZE is the point of
    ; naming it: dskw_fmt_probe cannot always tell 360K media from
    ; 720K in a 1.2MB drive, and this line is the one place the user can
    ; catch that before it costs them anything.
    ; "Format A: as 720K?" over "Spc=size  Enter=yes  Esc=no" (SPEC.md 22.12),
    ; the replace question's own two-line shape - and EVERY BYTE OF BOTH LINES
    ; IS IN FORMAT.DRV (SPEC.md 2.8.6), which is where the strings went with
    ; the code that letters them. The image is loaded by construction: the
    ; confirmation was armed by a probe that loaded it and is taken down by
    ; the fm_edit_end that drops it.
.fs_st_clone:                   ; THE TWO IMAGES' TWO-LINE PROMPTS, one body
    mov bx, fm_cloline          ; with the line's composer in BX (kernel size
    jmp short .fs_st_two        ; pass 20): fm_cloline leaves an EMPTY line,
.fs_st_fmt:                     ; never the previous one, if DISKOPS.DRV
    mov bx, dskw_fmt_line       ; cannot be re-read (its header). Both keep
.fs_st_two:                     ; BX, and so does fm_staty2 (a ladder)
    xor al, al                  ; line one, in the row area
    call bx
    call fm_staty2              ; ...and line two, the answers or the keys,
    mov al, 1                   ; where every other status line goes
    call bx
    jmp short .fs_stat_drawn

.fs_st_del:
    mov si, fm_s_delpr          ; "Delete NAME? Del=yes Esc=no", or
    call fm_scat_onam           ; "Delete NAME +contents? ..." for a folder
    mov si, fm_s_delq
    cmp byte [fm_odir], 0
    je .fs_stat
    mov si, fm_s_delq2
    jmp short .fs_stat
    ; --- 2. the resting state: this folder's size and the volume's free
    ;     space (SPEC.md 22.7). The two rungs that used to sit between here
    ;     and the editor walked a word table by index, and a code past the end
    ;     of it is what once made this whole ladder go SILENT - LD_EBAD
    ;     doubled through 2, 4, 8, 16, failed the bound and fell out of a
    ;     branch that draws nothing. toast_say carries that bound now, in one
    ;     place, for both tables.
.fs_st_space:                   ; BX = [fm_vp], from the top (banked:
                                ; kretc_di gives it back)
    mov si, fm_s_size
    call fm_scat                ; ...which leaves SI on fm_s_free, the string
                                ; after it (asserted there), and both figure
                                ; stagers preserve SI and store their own NUL
%ifdef OS88_BIGVOL
    mov ax, [bx+FS_USED]        ; bytes, and at least a K (SPEC.md 22.7.1)
    mov dx, [bx+FS_USEDH]
    call fm_szfig_k
    call fm_scat
    mov ax, [bx+FS_FREE]
    mov dx, [bx+FS_FREEH]
%ifdef OS88_FAT32
    call fm_szfig_free          ; bytes, or a FAT32 volume's KB (19.12.7)
%else
    call fm_szfig_k
%endif
%else
    mov ax, [bx+FS_USED]
    call fm_kbfig
    call fm_scat
    mov ax, [bx+FS_FREE]
    call fm_kbfig
%endif
    jmp short .fs_stat_drawn

.fs_stat:
    call fm_scat                ; stage it, then draw it on the status line
.fs_stat_drawn:
    mov dx, [fm_cy]
    add dx, [fm_staty]
    jmp fm_stat_line.inframe    ; ...and the line's ladder exit is OURS: this
                                ; routine's frame is the same kentc_di frame
                                ; fm_stat_line would push, so its body runs
                                ; under ours and its `jmp kretc_di` returns to
                                ; our caller (kernel size pass 18, -3: the
                                ; call and our own exit)

    ; THE SWAP PROMPT IS PAST THE EXIT (kernel size pass 11): in line it
    ; put Delete's and the space line's arms out of the ladder's short
    ; jumps. Only the ladder enters it, and its own exits jump back
.fs_st_swap:
    ; The swap prompt (SPEC.md 2.8.5): the row above says which disk is wanted
    ; and the status line says the keys, which is the format question's own
    ; two-line shape. [fm_fmtstep] picks the first line, so one mode does both
    ; halves and no ladder in this file gained a second value to know about.
    cmp byte [fm_fmtstep], 0
    je .fs_swap0
    mov al, 3                   ; (both arms' line 3)
    cmp byte [fm_swapwho], 0    ; step 1 names the disk the OPERATION is about,
    jne .fs_swapc               ; and BOTH images are loaded by the time it is
                                ; up - step 0 is the one that exists because
    call dskw_fmt_line          ; they are not (SPEC.md 2.8.6). Each says it
    jmp short .fs_swaprow       ; out of its own strings
.fs_swapc:
                                ; ...and the clone's is its source disk, which
    mov dl, CLV_LINE            ; is the same line CLS_SRC uses (SPEC.md
    call clo_call               ; 22.21.4). Both leave DI on the NUL, exactly
    jmp short .fs_swaprow       ; as fm_scat would have
.fs_swap0:
    mov si, fm_s_swap1
    call fm_scat
    mov si, fm_s_swapd          ; ...the drive letter, stamped
.fs_swapl:
    call fm_scat
.fs_swaprow:                    ; every arrival has stored its NUL: fm_scat,
    call fm_staty2              ; dskw_fmt_line (its refusal too) and clo_line
    mov si, fm_s_swapk
    jmp .fs_stat

    ; The clone's prompts (SPEC.md 22.21.1), in the two-line shape the replace
    ; question and the format confirmation already use. Which one is up is
    ; CL_STEP, inside the cloner's own claim, so this branch is the same six
    ; instructions whichever it is - and DISKOPS.DRV is loaded by construction,
    ; the prompt having been armed after mod_need and dropped with
    ; fm_edit_end. fm_cloline is what covers the case where construction did
    ; not hold after all.

; -----------------------------------------------------------------------------
; fm_stat_line - draw fm_hdrbuf at (content x + 8, DX), truncated to the
;                window's live width
; in:  fm_hdrbuf staged, DX = absolute y; fm_layout has run; lock held
; out: nothing (all registers preserved)
;
; A proc rather than the tail of fm_draw_status because the replace question
; (SPEC.md 22.3) needs it TWICE, on two rows. The truncation is not optional:
; 'Out of memory' is 104px and cw can legally be 94 (SPEC.md 22).
;
; IT IS ONE OPAQUE RUN AND THE PADDING IS THE ERASE (SPEC.md 22.13.1). It was
; a font_str over a band fm_status_only had filled - the erase-and-letter pair
; SPEC.md 6.1 exists to retire - and the pair is what made this line
; unrepaintable under a clip region: a fill clips per PIXEL and a glyph per
; whole CELL, so an edge crossing the line filled the visible rows and
; lettered none of them, the line went BLANK rather than stale, and the only
; safe answer left was to repaint the whole window. font_run takes both
; decisions per cell at once, so the caller cannot produce that failure and
; needs no gate.
; -----------------------------------------------------------------------------
; fm_staty2 - draw the FIRST of a two-line prompt, and re-stage the buffer
; in:  fm_hdrbuf holds line one; [fm_cy]/[fm_staty] locate the status area
; out: DI = fm_hdrbuf, ready for line two. DX clobbered
;
; Every two-line prompt - replace, format, disk swap, clone - drew line one in
; the row area and then restaged, in the same five instructions. fm_stat_row
; never writes DI (it walks fm_hdrbuf with BX), so DI is loaded first.
; -----------------------------------------------------------------------------
fm_staty2:
    mov dx, [fm_cy]
    add dx, [fm_staty]
    sub dx, FM_STAT2_DY
    mov di, fm_hdrbuf           ; ...first: fm_stat_row reads no DI and keeps
                                ; it (kentc_di), so this FALLS INTO it, its one
                                ; caller (vsp1 r2-big, -4)

; -----------------------------------------------------------------------------
; fm_stat_row is the same line drawn UP IN THE ROW AREA - line one of a
; two-line prompt (SPEC.md 22.20.1) - and the whole difference is that the
; scroll bar is up there. Without the inset the opaque run reaches [fm_rgt]-5
; and paints out the bar's frame, its track and its lower arrow for as long as
; the prompt is up, which is what a format question looked like in the field.
fm_stat_row:
    call kentc_di
    mov bx, FM_SB_W             ; BX = the extra right inset, px: FM_SB_W for
    jmp short fm_stat_line.l0   ; a line drawn in the ROW AREA, where the
fm_stat_line:                   ; scroll bar is (it was a .text byte, written
    call kentc_di               ; at both entries and read once)
.inframe:                       ; (fm_draw_status's own frame enters here)
    xor bx, bx
.l0:
    mov ax, [fm_cw]
    sub ax, 14                  ; 14, not 12: the pen below moved 6 -> 8 and
                                ; this is what keeps the same 6px of daylight
                                ; at the content's right edge
    sub ax, bx
    call fm_cells               ; AX = characters that fit - and never more
    or ax, ax                   ; of fm_hdrbuf than there is
    jz .out                     ; a window too narrow to hold one cell
    mov bx, fm_hdrbuf           ; PAD TO EXACTLY THAT WIDTH, spaces from the
    mov cx, ax                  ; string's NUL onward: an opaque space paints
.padf:                          ; background, so this both truncates a line
    cmp byte [bx], 0            ; too long for the window and blanks whatever
    je .padsp                   ; a longer previous line left behind - which
    inc bx                      ; is the band fill this replaces
    loop .padf
    jmp short .padz             ; it fills the width, or overruns it
.padsp:                         ; FROM THE NUL ON, UNCONDITIONALLY: the bytes
    mov byte [bx], ' '          ; past it are the previous line's tail, not
    inc bx                      ; NULs, so a per-byte "is this a NUL" test
    loop .padsp                 ; leaves them on the glass - measured as one
                                ; stray 'K' after 'Free 97K' where a New
                                ; Folder prompt had been
.padz:
    mov byte [bx], 0
    call fm_pen8                ; A MULTIPLE OF 8 (SPEC.md 11.94.3), the header
                                ; painter's pen exactly - the status line is
                                ; the SECOND string in this window drawn from
                                ; fm_hdrbuf and it shares the column, so the
                                ; two move together or the window is ragged -
                                ; and it is what earns font_run's single-store
                                ; path on the two mono adapters (SPEC.md 6.1)
    mov si, fm_hdrbuf
    call fm_brun                ; ink, and the background, in one pass
.out:
    jmp kretc_di

; -----------------------------------------------------------------------------
; The painters' small shared openings (kernel size pass 9): each is a run of
; two to four instructions that several callers spelled out, so each is one
; `call` there. Their contracts are on their first lines.
; -----------------------------------------------------------------------------
fm_cellxy:                      ; AX = a VISIBLE grid row, CX = its column ->
    push ax                     ; [fm_cellx] and [fm_celly] = the cell's
    mov ax, FMI_CELL_W          ; absolute top-left, AX = [fm_celly] too;
    mul cx                      ; clobbers DX. The grid painter and the
    add ax, [fm_cx]             ; selection cell, one copy
    mov [fm_cellx], ax
    pop ax
    mov dx, FMI_CELL_H
    mul dx
    call fm_rowy
    mov [fm_celly], ax
    ret

fm_isicon:                      ; ZF = 0 in the icon view: eight tests' byte
    cmp byte [fm_lview], 0      ; compare, five bytes each
    ret

fm_rowdiv:                      ; AX = a pixel offset into the row area ->
    mov cx, FM_ROW_H            ; AX = whole rows (a list row or an icon
    call fm_isicon              ; cell's height); CX = that height, DX the
    je fm_div                   ; remainder. fm_layout's fit and fm_hit's row
    mov cl, FMI_CELL_H          ; (CH is FM_ROW_H's 0: kernel size pass 21)
    jmp short fm_div
%if FM_ROW_H > 255 || FMI_CELL_H > 255
  %error "fm_rowdiv loads the icon cell's height into CL alone: CH is FM_ROW_H's high byte"
%endif
fm_div80:                       ; AX / FMI_CELL_W: the icon grid's columns,
    mov cx, FMI_CELL_W          ; for fm_layout and fm_hit alike
fm_div:
    xor dx, dx
    div cx
    ret

fm_cxrgt:                       ; AX = the content's left, CX = its right, and
    mov ax, [fm_cx]             ; the flags of `cmp ax, cx` - a degenerate
    mov cx, [fm_rgt]            ; content is `jg` (four callers' opening)
    cmp ax, cx
    ret

fm_tiles:                       ; AX = [fm_cx] rounded UP to a byte column,
    mov ax, [fm_cx]             ; CX = the scroll bar's left column rounded
    add ax, 7                   ; DOWN to one, less 1, and the flags of `cmp
    and ax, 0xFFF8              ; ax, cx` - `jg` is not one whole column.
    mov cx, [fm_rgt]            ; The band the scroll may blit and the
    sub cx, FM_SB_W-1           ; more-mark may tile, which are one band
    and cx, 0xFFF8
    dec cx
    cmp ax, cx
    ret

fm_cells:                       ; AX = a pixel width with the FLAGS of the
    jg .pos                     ; `sub` that made it -> AX = the whole 8px
    xor ax, ax                  ; cells in it: 0 for none, at most
.pos:                           ; FM_HDRMAX-1 (what fm_hdrbuf can hold). CL
    mov cl, 3                   ; clobbered. The header's, the status line's
    shr ax, cl                  ; and the list's name column's budgets
    cmp ax, FM_HDRMAX-1
    jb .r
    mov ax, FM_HDRMAX-1
.r:
    ret

fm_rowy:                        ; AX = a row band's offset in pixels -> its
    add ax, [fm_cy]             ; absolute top: four painters' last two lines
    add ax, FM_ROW_Y0
    ret

; fm_pen8_di: the same, with the `mov ax, di / add ax, [fm_lscr]` its callers
; spelt at the call (kernel size pass 14: it falls into the body)
fm_pen8_di:
    mov ax, di
    add ax, [fm_lscr]
fm_pen8:                        ; CX = the content's left edge + 8: the pen
    mov cx, [fm_cx]             ; every left-aligned run in this window starts
    add cx, FM_PEN_X            ; at - a MULTIPLE OF 8 (SPEC.md 11.94.3)
    ret

fm_brun:                        ; a BLACK-on-WHITE opaque run (SPEC.md 6.1):
    mov ax, (CWHITE << 8) | CBLACK ; CX/DX/SI as font_run takes them, AX the
    call KERNEL_SEG:cw_font_run ; colours - every run in this file is these
    ret                         ; (the .cold trampoline's tail, written here:
                                ; kern_small's since kernel size pass 20, and
                                ; kern_big's since 21, whose one other site,
                                ; os88ui's UI_RUN, makes the far call itself)

fm_vpdrv:                       ; DI = the acting window's block, AL = its
    mov di, [fm_vp]             ; drive: five callers' opening pair
    mov al, [di+FS_DRV]
    ret

; -----------------------------------------------------------------------------
; fm_scat - append a NUL string to a buffer
; in:  SI = NUL source, DI = destination
; out: DI -> the stored NUL (so the next append overwrites it); SI advanced
; clobbers: AL (internal helper)
; -----------------------------------------------------------------------------
fm_scat_onam:                   ; ...and then fm_onam after it: the
    call fm_scat                ; "Verb NAME" every editor prompt opens with
    mov si, fm_onam
fm_scat:
    lodsb
    mov [di], al
    inc di
    test al, al
    jnz fm_scat                 ; one taken branch a byte where it was a
    dec di                      ; jz and a jmp - and DI back ON the NUL
    ret

%ifndef OS88_BIGVOL
; -----------------------------------------------------------------------------
; fm_kbfig - stage one KB figure, or '?' for the not-known sentinel
; in:  AX = KB (0xFFFF = not known), DI = destination
; out: DI -> the stored NUL
; clobbers: AX, DI (the output), flags - both calls are fm_draw_status's, and
;           what follows each (fm_scat's lodsb, fm_stat_line's load) writes AX
;           before it reads it (kernel size pass 21)
;
; The sentinel is drawn rather than skipped: a Disk window whose mount failed
; still has a status line, and a blank one there reads as "no free space" -
; the one thing it must not be mistaken for (SPEC.md 22.7). kern_small's; the
; big build carries bytes and draws them with fm_szfig_k (22.7.1).
; -----------------------------------------------------------------------------
fm_kbfig:
    inc ax                      ; 0xFFFF, the sentinel, is 0 now...
    jz .unknown
    dec ax
    call fm_utoa
    mov ax, 'K'                 ; the letter AND its NUL, one store for both
    SKIPF2                      ; arms (kernel size pass 18, -4; the store
.unknown:                       ; shared, pass 21, -3)
    mov al, '?'                 ; ...and AH its 0
    mov [di], ax
    inc di
    ret
%else
%ifdef OS88_FAT32
; fm_szfig_free - the status line's free figure, DX:AX, for the window at BX:
; fm_measure stored it in KB on a FAT32 volume and in bytes on any other.
; ABOVE fm_szfig_x, whose 10KB-64KB arm falls into fm_szfig_k and never here
fm_szfig_free:
    push cx
    mov cl, [bx+FS_DRV]
    mov ch, 1
    shl ch, cl
    test [dsk_f32mask], ch
    pop cx
    jz fm_szfig_k               ; (CF = 0 out of the `test`)
    stc                         ; CF = 1: fm_szfig_k for a figure already in
    jmp short fm_szfig_k.in     ; KB (a FAT32 volume's free space, SPEC.md
%endif                          ; 19.12.7) - the same sentinel, the same two
                                ; decimals, K, M or G, and the same prologue
                                ; (kern_mega size pass 3, -5)
; -----------------------------------------------------------------------------
; fm_szfig_x - a size in the unit a person reads (SPEC.md 22.7.1)
; fm_szfig_k - ...never below K, and DX = 0xFFFF draws '?'
; in:  DX:AX = bytes, DI = destination (10 bytes: `10239.99K` and a NUL)
; out: DI -> the stored NUL
; clobbers: DI (the output), flags
;
; Bytes under 10KB, exact and short: `1234`. From 10KB whole KB and two
; decimals with a K, from 10MB whole MB and two decimals with an M -
; `113.37K`, `40.00M`. The decimals are hundredths of the unit, TRUNCATED
; like the whole part, so no figure ever claims more than is there. The
; columns take the first entry; the status line takes the second, because a
; free-space figure without a unit is a number to wonder about, and its
; sentinel is the one a failed mount leaves (22.7).
; -----------------------------------------------------------------------------
fm_szfig_x:
    or dx, dx
    jnz fm_szfig_k
    cmp ax, 10240
    jb fm_ultoa_x               ; bytes: the dword printer, tail-called
fm_szfig_k:
%ifdef OS88_FAT32
    clc                         ; bytes (fm_szfig_free's KB arm: CF = 1)
.in:
%endif
    push ax
    push bx
    push cx
    push dx
    mov cx, '?'                 ; the not-known sentinel is a high half of
    inc dx                      ; FFFF: '?' and no figure (22.7). CX and not
                                ; CL: CH = 0 is the NUL the tail stores with
                                ; the unit (kernel size pass 18, -2)
    jz .unit1
    dec dx
    mov cl, 'K' - 2             ; +2 a step: 'K' after one, 'M' after two
%ifdef OS88_FAT32
    jnc .step                   ; (no push, mov, inc or dec writes CF)
    inc cx                      ; KB already: 'K', and nothing fell off yet,
    inc cx                      ; so .00
    xor bx, bx
    jmp short .kb
%endif
.step:                          ; --- DX:AX >> 10, BX = what fell off ---
    mov bx, ax
    and bh, 3                   ; BX = the remainder, 0..1023 of the unit
    mov al, ah                  ; >> 8 ...
    mov ah, dl
    mov dl, dh
    xor dh, dh
    shr dx, 1                   ; ... >> 2 more
    rcr ax, 1
    shr dx, 1
    rcr ax, 1
    inc cx
    inc cx
.kb:
    or dx, dx                   ; still 10,240 of this unit or more: the
    jnz .step                   ; next one. Bytes -> K always stops by M,
    cmp ax, 10240               ; whose most is 4,095 - so this loop runs
    jae .step                   ; once or twice
%ifdef OS88_FAT32
    cmp cl, 'O'                 ; the KB arm's third unit: K, M, then G
    jne .unit                   ; (its most is 2,048, the 2TB ceiling)
    mov cl, 'G'
.unit:
%endif
    call fm_ultoa_x             ; the whole units (DX = 0 here)
    mov byte [di], '.'
    inc di
    xchg ax, bx                 ; AX = the remainder, 0..1023 of the unit
    mov dx, 25
    mul dx                      ; x 100 / 1024 = x 25 / 256: AH = hundredths,
    mov al, ah                  ; 0..99, and the product fits AX (<= 25,575)
    aam                         ; AH = tens, AL = units
    add ax, '00'
    xchg al, ah
    mov [di], ax                ; both digits, the leading zero kept
    inc di
    inc di
.unit1:
    mov [di], cx                ; the unit, or '?', and the NUL after it
    inc di
    jmp kretc_dx
%endif

; -----------------------------------------------------------------------------
; fm_utoa - unsigned word to decimal ASCII, no leading zeros
; in:  AX = value, DI = destination (needs up to 6 bytes: 5 digits + NUL)
; out: DI -> the stored NUL
; clobbers: nothing else (internal helper)
; Digits are pushed least-significant first, then popped in print order.
; -----------------------------------------------------------------------------
fm_utoa:
    push dx                     ; ...and fm_ultoa's own header already says it
    xor dx, dx                  ; is "fm_utoa's shape with the 32-bit divide
    call fm_ultoa_x             ; done in two steps". This makes that literal:
    pop dx                      ; a word IS a dword with a zero high half. The
    ret                         ; push is what keeps "clobbers DI only" true -
                                ; fm_ultoa_x preserves DX, but the zero here
                                ; is this routine's own. Five digits cost five
                                ; extra `div r16` (~168 us) against a repaint
                                ; whose single text row is 71 ms

; -----------------------------------------------------------------------------
; fm_ultoa - unsigned dword to decimal ASCII, no leading zeros
; in:  DX:AX = value, DI = destination (needs up to 11 bytes: 10 digits + NUL)
; out: DI -> the stored NUL
; clobbers: nothing else (internal helper)
; fm_utoa's shape with the 32-bit divide done in two steps: hi/10 first,
; its remainder riding into the lo divide as the high half, so the pushed
; digit is the true dword remainder and the loop repeats on the quotient.
; -----------------------------------------------------------------------------
fm_ultoa_x:
    ; STKBALANCE-LOOP: one digit pushed a turn and the second loop pops them; the count is in CX
    push ax
    push bx
    push cx
    push dx
    push si

    mov si, 10
    xor cx, cx                  ; CX = digit count
.div:
    mov bx, ax                  ; BX = lo, briefly
    mov ax, dx
    xor dx, dx
    div si                      ; AX = hi quotient, DX = its remainder
    xchg ax, bx                 ; AX = lo, BX = hi quotient
    div si                      ; (rem:lo)/10 -> AX = lo quotient, DX = digit
    add dl, '0'
    push dx
    inc cx
    mov dx, bx                  ; DX:AX = the running quotient
    mov bx, ax
    or bx, dx
    jnz .div
.emit:
    pop ax
    mov [di], al
    inc di
    loop .emit
    mov byte [di], 0

    jmp kretc_si

; -----------------------------------------------------------------------------
section .bss

; --- per-window state (SPEC.md 22): the kind's KD_POOL, one block per window
                                ; (fmv_ux1..uy2, the paste's pending union,
                                ; went in kernel size pass 21: fm_paste_res
                                ; folds into wm_dmg_x1..y2 directly)
%ifdef FM_MSEL
%ifdef OS88_FAT32
fm_pool:    resb 5*63           ; kern_mega: FS_CWDH, SPEC.md 19.12.3
 %if FM_NSLOT*FS_SIZE != 5*63
  %error "files: fm_pool's literal has drifted from FM_NSLOT x FS_SIZE"
 %endif
%else
fm_pool:    resb 5*61           ; FM_NSLOT x FS_SIZE: SPEC.md 22.27's 8 a
 %if FM_NSLOT*FS_SIZE != 5*61   ; block went into the listing claim (22.6.4)
  %error "files: fm_pool's literal has drifted from FM_NSLOT x FS_SIZE"
 %endif
%endif
fm_anch:    resw 1              ; the Shift anchor (SPEC.md 22.27), an index
                                ; into the front window's listing, 0FFFFh none
                                ; - a WORD since SPEC.md 22.6.4
%elifdef KERN_BIG
fm_pool:    resb 5*61           ; FM_NSLOT x FS_SIZE (5 x 61; a literal per
 %if FM_NSLOT*FS_SIZE != 5*61   ; the no-forward-ref-in-bss rule - so the equs
  %error "files: fm_pool's literal has drifted from FM_NSLOT x FS_SIZE"
 %endif                         ; check it, or growing the block silently
%else                           ; overruns the pool into the words below it
fm_pool:    resb 5*24
 %if FM_NSLOT*FS_SIZE != 5*24
  %error "files: fm_pool's literal has drifted from FM_NSLOT x FS_SIZE"
 %endif
%endif

; --- the acting window, published by fm_vp_set and read everywhere ----------
fm_vp:      resw 1              ; -> its 16-byte state block above
fm_vseg:    resw 1              ; its VIEW_SEG cache segment (SPEC.md 2.3)
fm_vinst:   resw 1              ; -> its instance record, 0 = unowned

; --- app_launch has no argument channel: the target rides here (SPEC 22.1) --
fm_seed_drv: resb 1             ; drive for the next fm_kinit
fm_seed_cwd: resw 1             ; its directory's first cluster
%ifdef OS88_FAT32
fm_seed_cwh: resw 1             ; ...its high word (19.12.3)
%endif
fm_seed_nam: resw 1             ; -> fm_snam, or 0 = derive the title
fm_snam:     resb 17            ; the seeded folder name, COPIED (fm_name is
                                ; reused by the repaint before the drain)

fm_tdirty:  resw 1              ; the window whose caption fm_settitle just
                                ; rewrote and nobody has drawn yet, or 0. A
                                ; POINTER, not a flag: fmv_sync can retitle a
                                ; window from ld_run, which holds no lock, so
                                ; the redraw is spent later - by fm_repaint,
                                ; now the only caller of fm_title_flush
                                ; (SPEC.md 22.17 retired the other) - and it
                                ; must not be spendable on some other window
                                ; that repainted in between
fm_cmdwin:  resw 1              ; fm_oncmd/fm_rclick scratch: the acting
                                ; window ptr, held across the dispatch
                                ; (fm_rcmdid, the FMC_* a context menu chose,
                                ; is fm_dgdrv's byte now: at the end)

; The name being typed is ONE buffer for all four windows: only the front
; window receives W_ONKEY (SPEC.md 13), so only one editor can ever be live,
; and fm_edit_arm clears every other block's FS_EDIT to keep it that way.
fm_elen:    resb 1              ; characters typed so far (0..12)
fm_ebuf:    resb 13             ; the name being typed, NUL-terminated
%if fm_ebuf != fm_elen + 1
  %error "fm_edit_end and files_init_x empty fm_elen and fm_ebuf[0] with ONE word store"
%endif

; What Rename/Delete was armed ON, captured at arm time by fm_stage_onam for
; the same one-live-editor reason - and because fm_name, the only other copy
; of a display name in this module, is rewritten for every row the painter
; draws (SPEC.md 22).
%ifdef FM_MSEL
fm_ftype:   resw 1              ; fm_stage_name: SPEC.md 19 type word - HERE,
                                ; so it and fm_onam are one (type word, 13-byte
                                ; name) pair, which is a list record (22.27)
%endif
fm_onam:    resb 13             ; the target's 8.3 display name
%ifdef FM_MSEL
 %if fm_onam != fm_ftype+2
  %error "fm_mw_rec copies fm_ftype and fm_onam as one 15-byte record"
 %endif
%endif
fm_odir:    resb 1              ; 1 = it is a folder, so Delete means rmdir

; --- fm_layout's mirrors of the acting window's hot fields (SPEC.md 22.1) ---
; Read-only snapshots refreshed at the head of every fm_layout, because
; fm_draw_core has no register free to carry a state-block pointer through
; 400 lines. fm_lscr is the one that is written, and fm_clamp_scroll is the
; one place it is written back into the block.
FM_LREC     equ FS_2UP + 1      ; the state block's first 15 bytes...
fm_lrec:    resb FM_LREC        ; ...as fm_layout copies them, whole
fm_lsel     equ fm_lrec + FS_SEL
fm_lscr     equ fm_lrec + FS_SCRL
fm_lnf      equ fm_lrec + FS_N
fm_ldrv     equ fm_lrec + FS_DRV
fm_lmok     equ fm_lrec + FS_MOK
fm_lview    equ fm_lrec + FS_VIEW
fm_ledit    equ fm_lrec + FS_EDIT
fm_l2up     equ fm_lrec + FS_2UP ; 1 = a two-line prompt's FIRST line is on
                                ; the glass, up in the ROW AREA where only a
                                ; whole repaint can erase it (SPEC.md 22.20.1).
                                ; It was a .text byte so that fm_status_only
                                ; read a 0 before anything wrote one - but
                                ; fm_status_only's first act is fm_layout,
                                ; which writes it
%if FS_SEL >= FM_LREC || FS_SCRL >= FM_LREC || FS_N >= FM_LREC-1 || FS_DRV >= FM_LREC || FS_MOK >= FM_LREC || FS_VIEW >= FM_LREC || FS_EDIT >= FM_LREC
  %error "fm_lrec mirrors the state block's first FM_LREC bytes: every fm_l* field has to sit inside them"
%endif
                                ; (fm_wased, FS_EDIT as a click found it, is
                                ; fm_dgdrv's byte too: at the end)
fm_statowed: resb 1             ; 1 = this click or keystroke retired a
                                ; verdict, so the status line owes a redraw
                                ; that the cheap paths do not provide - the
                                ; two selection bands (SPEC.md 22.9) and now
                                ; a scroll, which draws no text at all (22.11)
fm_cmdchg:  resb 1              ; FMD_*: how much of the acting window the
                                ; FMC_* just run changed (SPEC.md 22.13). It
                                ; was fm_cmdline, holding 0/1 for "the whole
                                ; window"/"the status line", and there was
                                ; nowhere in it to say NOTHING - the name
                                ; described one of its values rather than
                                ; what it held, which is the shape SPEC.md
                                ; 48.22.1 is about
fm_swapwho: resb 1              ; mode 6 serves TWO modules now (SPEC.md
                                ; 22.21.4): 0 = the formatter, 1 = the
                                ; cloner. Written by whichever command armed
                                ; the prompt and read by its one Enter, so
                                ; there is no state to go stale - and one byte
                                ; against a second FS_EDIT value that four
                                ; ladders in this file would have to know
fm_fmtstep: resb 1              ; the swap prompt's step (SPEC.md 2.8.5):
                                ; 0 = the system disk is wanted, 1 = the disk
                                ; to be formatted. Not per window for
                                ; fm_fmtrow's reason - at most one status-line
                                ; confirmation exists in the machine at a time.
                                ; The byte after fm_swapwho: the two commands
                                ; that arm the prompt write both as one word
%if fm_fmtstep - fm_swapwho != 1
  %error "fm_c_format and fm_c_clone arm the swap prompt with one word store: fm_fmtstep is the byte after fm_swapwho"
%endif
fm_fmtrow:  resb 1              ; the dskw_fmt_tab row the FORMAT confirmation
                                ; (SPEC.md 22.12) was built from, banked when
                                ; the mode was armed. Not per-window, because
                                ; fm_edit_arm clears every OTHER block's
                                ; FS_EDIT - at most one confirmation exists in
                                ; the machine at a time, which is the same
                                ; thing that lets fm_onam and fm_ebuf be
                                ; single copies
fm_fmtalt:  resb 1              ; the OTHER row this drive makes, or 0FFh -
                                ; what Space swaps fm_fmtrow with (SPEC.md
                                ; 18.96.4), for fm_fmtrow's reason. RIGHT
                                ; AFTER IT, so the pair is one word: the probe
                                ; (dskw_fmt_probe_x, in FORMAT.DRV) stores its
                                ; AL/AH answer with one `mov`, and Space swaps
                                ; the halves (kernel size pass 14)
%if fm_fmtalt - fm_fmtrow != 1
  %error "the probe stores its AX as [fm_fmtrow] and Space swaps it as a word: fm_fmtalt is the byte after fm_fmtrow"
%endif

fm_delt:    resw 1              ; [ticks] at the last DELETE key fm_onkey saw,
                                ; arming and confirming alike (SPEC.md 22):
                                ; the same key does both, so the answer has to
                                ; be told from the question's own typematic
                                ; repeat. Not per-window - only the front
                                ; window is sent keys, and at most one
                                ; confirmation exists in the machine at a time
fm_pressx:  resw 1              ; fm_onclick's press point, ABSOLUTE - the
fm_pressy:  resw 1              ; drag tracks in screen coordinates (22.4)
%ifdef KERN_BIG
fm_dbtn:    resb 1              ; which header button is DRAWN pressed, 0 =
                                ; none (SPEC.md 22.18). fm_setdown is its one
                                ; writer and the four drawing paths ask
fm_dvp:     resw 1              ; ...and whose. There can be FOUR Disk windows
                                ; and this byte is one, so the painter needs
                                ; to know the pressed button is THIS window's
                                ; or a damage repaint behind the drag draws it
                                ; pressed in a window nobody touched
%endif
fm_dgidx:   resw 1              ; fm_drag: the row it began on...
fm_dgwin:   resw 1              ; ...the window it began in...
fm_dgx      equ fm_pressx       ; where the outline is DRAWN (fm_dgxor) - in
fm_dgy      equ fm_pressy       ; the PRESS POINT'S two words (kernel size
                                ; pass 21, -4 .bss). Their lives do not meet:
                                ; fm_onclick_x writes the press at its entry
                                ; and reads it for the last time to pass it
                                ; to fm_drag in CX/DX (fdlg's FDH_CLICK reads
                                ; it before that), and only fm_dgmove, inside
                                ; fm_drag's or DESK.DRV's sc_m_move's tracking
                                ; loop, writes the outline's. No click is
                                ; dispatched while a drag tracks: both loops
                                ; are the UI task's own, inside a click

fm_cx:      resw 1              ; fm_layout: content left (abs)
fm_cy:      resw 1              ; fm_layout: content top (abs)
fm_cw:      resw 1              ; fm_layout: content width
fm_rgt:     resw 1              ; fm_layout: content right (abs, inclusive)
fm_staty:   resw 1              ; fm_layout: status text top (content-rel)
fm_listb:   resw 1              ; fm_layout: first row below the row area
fm_fit:     resw 1              ; fm_layout: whole rows that fit
fm_cols:    resw 1              ; fm_layout: grid columns (1 in list view)
fm_total:   resw 1              ; fm_layout: total rows
fm_nch:     resw 1              ; fm_layout: list-view name chars that fit
%if fm_cy != fm_cx+2 || fm_cw != fm_cx+4 || fm_rgt != fm_cx+6 || fm_staty != fm_cx+8 || fm_listb != fm_cx+10 || fm_fit != fm_cx+12 || fm_cols != fm_cx+14 || fm_total != fm_cx+16 || fm_nch != fm_cx+18
  %error "fm_layout stores fm_cx..fm_nch with stosw: they must be consecutive words in this order"
%endif

fm_shown:   resw 1              ; draw scratch: rows drawn this paint
fm_rlo:     resw 1              ; draw scratch: the visible rows fm_draw_lrows
fm_rhi:     resw 1              ; is to letter, [lo, hi) - every one of them
                                ; for a full paint, the ones a blit EXPOSED
                                ; for a scroll (SPEC.md 22.11)
fm_sdlt:    resw 1              ; scroll scratch: the signed row delta the
                                ; clamp actually took, which is what all of
                                ; the drawing below it is a function of
fm_fsize:   resw 1              ; fm_stage_name: entry size, bytes (lo word)
fm_fsizeh:  resw 1              ; ...and its high word (SPEC.md 19)
%ifndef FM_MSEL
fm_ftype:   resw 1              ; fm_stage_name: SPEC.md 19 type word
%endif
; THE GRID'S SCRATCH IS THE LIST'S (kernel size pass 21, -6 .bss). The icon
; view and the list view never draw in one call: fm_draw_rcore takes ONE arm
; by fm_isicon, and fm_scrollpaint - the blit tier, the only other writer of
; [fm_rlo]/[fm_rhi] and the only user of [fm_by1] - is the LIST's alone
; (fm_scroll_by sends the icon view to its .rows tier, whose .thumb tail reads
; none of the five). Every paint holds the gfx lock, so no other window's
; paint can interleave with one in progress. fm_sel_bar's icon arm is the
; other writer of [fm_cellx], and it too is the icon view's
fm_vrow     equ fm_rlo          ; grid scratch: visible row / column
fm_vcol     equ fm_rhi
fm_cellx:   resw 1              ; grid scratch: current cell origin (abs)
fm_celly:   resw 1
fm_by1      equ fm_cellx        ; scroll scratch: the blit band's top row,
                                ; fm_row16's base (its x1, x2 and y2 are
                                ; fm_scrollpaint's registers and stack)
fm_name:    resb 17             ; NUL-safe copy of one 16-byte name field
fm_hdrbuf:  resb 48             ; = FM_HDRMAX (a literal per the no-forward-
                                ; ref-in-bss rule). The header is 22 bytes at
                                ; most; the size comes from the status line's
                                ; worst case, "Delete NAME +contents? Del=yes
                                ; Esc=no", which is staged whole and truncated
                                ; afterwards
fm_numbuf   equ fm_name         ; fm_ultoa scratch, 10 digits + NUL - ONE
                                ; BUFFER, TWO NAMES (kernel size pass 13): its
                                ; one writer is fm_draw_lrow's size column,
                                ; AFTER that row's name has been lettered out of
                                ; fm_name, and every reader of fm_name stages it
                                ; first (fm_stage_name; fm_newwin's seed copies
                                ; it before any row can repaint)
                                ; - and 11 bytes is the most it needs, of 17
fm_dgdrv:   resb 1              ; fm_drag: the drop target's drive, banked
                                ; past fm_hit - HERE, after fm_hdrbuf's 17 +
                                ; 48 odd bytes, so that every .bss word after
                                ; this file keeps the parity it had (a 286's
                                ; wait state on each one that went odd). It
                                ; sat beside fm_dgon, written twice and read
                                ; nowhere, and the 1-byte fm_bsspad did this
                                ; job (kernel size pass 17: -2 .bss, -10)
; ...AND IT IS THREE BYTES' WORTH OF LIFE IN ONE (kernel size pass 21, -2
; .bss: the two that went were above fm_wased's successors, so every word
; from fm_statowed down keeps its parity and fm_lrec's go even). Each is
; spent inside one UI-task event, and no two of the events can nest:
fm_wased    equ fm_dgdrv        ; NOT a mirror: FS_EDIT as it stood BEFORE a
                                ; click's fm_edit_end cleared it (fm_click_in).
                                ; Read from memory by fm_rclick_x alone, a few
                                ; instructions on, before its popup; a left
                                ; click takes it in AL (22.2)
fm_rcmdid   equ fm_dgdrv        ; the FMC_* a context menu chose, handed from
                                ; fm_rclick_x (after the popup) to ui_rcmd,
                                ; which ui.inc runs as soon as it returns -
                                ; one UI task, one popup (SPEC.md 12.4). And
                                ; fm_dgdrv itself lives inside fm_dgdrop, a
                                ; LEFT click's drag, whose span calls neither

section .text

section .cold                   ; far entries (SPEC.md 2.6): the resident
                                ; thunks in kernel.asm far-call these, and
                                ; these near-call the bodies above - so every
                                ; routine here keeps its ordinary near `ret`
; (...and fmf_fm_utoa, FORMAT.DRV's decimal formatter, went in kernel size
; pass 13: the image reaches fm_utoa through wm_cbd, so a second copy of real
; code is still not in it and neither is a resident far entry.)
%ifdef KERN_SMALL               ; the compressor's selection test: DISKOPS.DRV
fmf_fm_stage_onam:      call fm_stage_onam  ; is exactly 7 KB on kern_small,
                    retf                    ; so it keeps the far entry there
%endif                                      ; and takes wm_cbd on kern_big
fmf_files_open:         call files_open_x
                    retf
                                        ; `call` nor `retf` touches it

section .text

; -----------------------------------------------------------------------------
; fm_reloc - the compactor moved a Disk window's listing cache (SPEC.md 66.2)
; in:  BX = the base segment it WAS at, DX = the base it is at NOW
; out: nothing; every register preserved
;
; TWO NAMING WORDS, which is the pair that decided SPEC.md 66's whole shape:
; FS_VSEG in the window's own state block, and [fm_vseg], the global mirror
; fmv_fit's comment calls "what every reader looks at". A relocation that
; poked one word would move the block, update the state block, and leave every
; painter reading the old address - which is why relocation is a CALLBACK.
;
; It finds the owner BY VALUE - the fm_pool block whose FS_VSEG is the old
; base - because the compactor knows a claim and not a window, and the word
; equal to the moved block's base is the word naming it: two live windows
; never share a listing (fmv_bcast copies one's CONTENTS into the other's own
; claim). It walked the Disk instances until kernel size pass 21 (-16 `.text`,
; and five blocks where it was INST_MAX records). A block no live window
; stands on can hold a stale FS_VSEG, and re-pointing one is harmless: on this
; build nothing reads a free block's FS_VSEG before fm_kinit_x stores 0 over
; it (kern_small, which DOES free a stale one there, has no fm_reloc - its
; cache is shed, never moved). kern_small's mem_evw finds the same five words
; the same way (SPEC.md 50.6.13).
; -----------------------------------------------------------------------------
%ifndef KERN_SMALL              ; purgeable there, so it is shed and never moved
fm_reloc:
    push si
    mov si, fm_pool + FS_VSEG
.scan:
    cmp [si], bx
    jne .next
    mov [si], dx
.next:
    add si, FS_SIZE
    cmp si, fm_pool + FS_VSEG + FM_NSLOT*FS_SIZE
    jb .scan
    cmp [fm_vseg], bx           ; ...and the mirror, which is the half a word
    jne .out                    ; poke would have missed
    mov [fm_vseg], dx
.out:
    pop si                      ; ...and NEITHER AX NOR CX IS BANKED: neither
    ret                         ; is written on any arm of this routine
%endif                          ; KERN_SMALL - fm_reloc is kern_big's

