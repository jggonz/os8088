; =============================================================================
; os8088 - ctrl.inc
;
; The Control Panel window (SPEC.md 31): a two-pane browser. The LEFT pane
; is the list of panel items, one row each, the selected row drawn as a
; black bar with white text; the RIGHT pane is that item's settings page.
; Item 0 is 'Scheduler' - the scheduler mode (SPEC.md 8.2), "Pre-emptive"
; or "Cooperative", as a pair of radio rows - and is the selection at boot,
; so the panel opens showing it with no click needed.
;
; The two panes are joined only by the item table (cp_items, SPEC.md 31.1):
; one CP_ISTRIDE-byte record per item (8 on kern_big, 6 on kern_small)
; holding its list name and its page's paint and click procs. cp_paint and
; cp_onclick know nothing about scheduling; they draw the list, the divider,
; and whatever the selected record points at.
; Adding a second item is a table row plus a paint/click pair - no change to
; the pane machinery.
;
; Structurally still a simple kind (SPEC.md 29): task-less and pool-less,
; with a KD_INIT (cp_kinit, the release and drag edges) and one .bss buffer
; (cp_sbuf, cp_stage's landing ground). Nothing exists at boot; an instance lives
; only while its window is open, and the kind's cap is 1. The one byte of
; panel state is cp_sel, the selected item, kept as initialised .text data
; (init 0 = Scheduler) so nothing has to be zeroed at boot; it persists
; across opens, which with one item is indistinguishable from resetting.
; The scheduler PAGE keeps no state at all: it reads the global mode live
; from [sch_coop], so the panel can never disagree with the kernel (or
; with the About box and the Task Manager, which read the same byte) and a
; mode changed from anywhere else still paints correctly.
;
; Concurrency: both callbacks - and therefore every page proc they dispatch
; to - run on the UI task with the gfx lock ALREADY HELD by the caller
; (wm_draw_win for W_PAINT, ui.inc's dispatch for W_ONCLICK, SPEC.md 11/13),
; so they draw straight through the vga12/font primitives and must never
; call gfx_lock/gfx_unlock - the lock is not reentrant and re-acquiring it
; would deadlock the GUI (SPEC.md 7). They never block, never spawn, make no
; BIOS calls, and preserve every register. cp_onclick repaints in place and
; only what changed: a new selection redraws the two list rows that changed
; and swaps the page (SPEC.md 31.1.4), a mode flip redraws just the two 12x12
; glyph boxes.
; Never wm_paint_all, never a whole-window redraw. Flipping the mode from
; inside a callback is safe - sched_mode_set is one guarded byte store and
; needs no rendezvous (SPEC.md 8.2). Other windows that show the mode (the
; About box's third line, SPEC.md 14) are already painted, so a flip also
; posts [cp_dirty] - ui_task's step 3 does the wm_paint_all outside the
; lock, exactly like inst_launch and ld_pending (SPEC.md 13).
;
; Everything is laid out from the window's live W_X/W_Y via wm_content, so
; the panel survives dragging (SPEC.md 31.1).
; =============================================================================

; --- content geometry, content-relative (pinned in SPEC.md 31.1) -------------
%ifdef KERN_MEGA                ; [CSEG x] is bare in this file, as in
 %xdefine CTL_CSEGK CSEG        ; hiber.inc: `ds:` is a non-BP operand's
 %define CSEG
%endif                          ; default already, and no [CSEG x] here has
                                ; a BP base (t_cswrite checks; kern_mega
                                ; size pass 3)
CP_CW     equ 318               ; content width  (frame 320 - 2 borders)
CP_CH     equ 132               ; content height (frame 151 - border - title;
                                ; the frame grew from 120 when the Date/Time
                                ; page took its two option rows - SPEC.md
                                ; 31.5 - rather than that page being cramped,
                                ; and from 140 when a THIRD driver published a
                                ; page and the list needed a ninth row. Every
                                ; other page just has more white below.)
                                ;
                                ; 151 IS THE MINIMUM THAT HOLDS NINE ROWS and
                                ; it was chosen as the minimum on purpose: CGA
                                ; is 200 rows with a 20px bar and a 24px dock,
                                ; so wm_fit's ceiling is 176 - 1 - 20 = 155 and
                                ; the panel has 4px of margin left. The next
                                ; page after this one does not fit the machine
                                ; this project is calibrated against, and the
                                ; answer then is a scrolling list, not a taller
                                ; window.

; --- left pane: the item list -----------------------------------------------
CP_DIVX   equ 88                ; divider column: left pane is x 0..CP_DIVX-1
CP_IX     equ 6                 ; item label x
CP_I0Y    equ 6                 ; first item row: top
CP_IROWH  equ 14                ; row pitch (also the row's hit band height)
CP_IBH    equ 12                ; selection bar height inside the row
CP_ITDY   equ 2                 ; label baseline offset (8px font in 12px bar)
CP_IBX1   equ 2                 ; selection bar left edge
CP_IBX2   equ CP_DIVX - 3       ; 85: selection bar right edge
%ifdef KERN_BIG
%include "cpwlay.inc"           ; the wide face's numbers (SPEC.md 135.3, 135.4)
%endif

%ifdef DOCK_OPT
; --- THE LIST SCROLLS (SPEC.md 31.1.5) ----------------------------------------
; Nine rows fit the pane. A list that is longer shows EIGHT and puts two arrows
; in the ninth row's place, the Drivers page's own (31.1.1) - so a machine with
; nine rows or fewer sees exactly the list it always did.
CP_LALL   equ (CP_CH - CP_I0Y) / CP_IROWH   ; 9: rows shown with no arrows
CP_LVIS   equ CP_LALL - 1                   ; 8: ...and while it scrolls
CP_LAY    equ CP_I0Y + CP_LVIS * CP_IROWH   ; 118: the arrows' top row
CP_LAH    equ 12                            ; ...and their height
CP_LAX0   equ 22                            ; up arrow's left edge
CP_LAX1   equ 52                            ; down arrow's left edge

%endif
; --- right pane: the selected item's page -----------------------------------
CP_RX     equ 96                ; pane left edge (pane top = content top)
CP_PRGT   equ CP_CW - CP_RX - 1 ; ...and its LAST COLUMN, as an offset from
                                ; DI. A paint proc is handed DI = the PANE
                                ; left (cp_page adds CP_RX before dispatch),
                                ; so a line erase that reaches `di + CP_CW`
                                ; runs CP_RX pixels past the window's right
                                ; edge and paints the desktop

; --- Scheduler page, PANE-relative ------------------------------------------
; The staging buffer for SPEC.md 2.8.6's page strings (see cp_stage, below).
; **A %assign and not an `equ`**, because CPS's length guard is a preprocessor
; `%if` and the preprocessor cannot see an `equ`. 28 is not arbitrary: a page
; string has to fit the pane's 27-character limit (the Display caption's own
; comment records it), so 27 + NUL is the widest string this panel can
; usefully carry. CPS asserts every string against it at ASSEMBLY time and
; cp_stage bounds the copy at RUN time, so neither a new string nor a
; hand-written `db` can walk off the end of it.
%assign CP_SBUF 28

; CPS - define one image string, and refuse it if it cannot be staged
%macro CPS 2
%1: db %2, 0
%strlen CPSLEN %2
  %if CPSLEN + 1 > CP_SBUF
    %error "ctrl: a Control Panel page string is longer than CP_SBUF - it cannot be staged, and it does not fit the pane either (SPEC.md 31.1)"
  %endif
%endmacro

; CPSTAGE  <string>          - load an image string and stage it
; CPSTAGEX <table>[, index]  - load one THROUGH an image table and stage it
;
; **These two are the only sanctioned way to name a string above**, and
; tools/os88ovlchk.py enforces it: a `.modc` data label mentioned anywhere but
; its own definition, another data directive in the image, or one of these
; macros fails the build. That is what closes the hole the old gate had - it
; could see `lodsb` in a module image and could not see a MISSING `call
; cp_stage` or a MISSING `cs:`, both of which draw rubbish on a page a user
; opens and neither of which moves a single byte.
%macro CPSTAGE 1
    mov si, %1
    call cp_stage
%endmacro
%macro CPSTAGEX 1-2 si
    mov si, [cs:%2 + %1]
    call cp_stage
%endmacro
; CPSTAGEN <table> - entry AL of an image table, staged; clobbers AX. On
; kern_big `call cp_stagen` and the table's word (5 bytes); kern_small, with
; two sites, spells it out (kern_mega size pass 3)
%ifdef KERN_BIG
%macro CPSTAGEN 1
    call cp_stagen
    dw %1
%endmacro
%else
%macro CPSTAGEN 1
    cbw
    shl ax, 1
    xchg si, ax
    mov si, [cs:si + %1]        ; CPSTAGEX's body, spelled out so that
    call cp_stage               ; t_toast's one level of expansion sees the table
%endmacro
%endif

; CPOFF <label>, <reg> - an image offset into a register, for a reader that
; names CS itself (ES = CS through PUSH_CSDATA, or a `cs:` operand): a
; `mov`, three bytes, where the `lea reg, [cs:label]` it replaces was five
; only so the gate could see the CS (kern_mega size pass 3). The third
; sanctioned way to name an image label, and the gate's list says so
%macro CPOFF 2
    mov %2, %1
%endmacro

CP_PMX    equ 2                 ; left margin for the heading and the caption
CP_PHY    equ 6                 ; 'Scheduler' heading text row
CP_PGX    equ 4                 ; radio glyph left edge
CP_GW     equ OS88UI_GW         ; the shared control's 12x12 glyph
                                ; (apps/os88ui.inc). NAMED rather
                                ; than repeated: nine layout equs
                                ; below derive row bottoms from it
CP_PR0Y   equ 26                ; first radio row: glyph top
CP_PROWH  equ 20                ; row pitch: row i glyph top = CP_PR0Y + i*20
CP_PLX    equ CP_PGX + 18       ; 22: label text x
CP_PLDY   equ 2                 ; label baseline offset (8px font in 12px box)
CP_PCAPY  equ 74                ; caption text row
CP_PCAP2  equ CP_PCAPY + 9      ; 83: second caption row. Only the mono answer
                                ; uses it - the caption is the lowest thing on
                                ; every page, so a second 8px line fits inside
                                ; CP_CH (132) with room to spare

%ifdef OS88_THEME
; --- Theme page (SPEC.md 76.4): TWO groups, so a 16px pitch and not CP_PROWH's
; 20. The Sound page's CPS_ROWH is the precedent - four radios, two headings
; and a two-line caption do not fit CP_CH (132) at the Scheduler page's pitch,
; and the pane is the same height on every adapter.
CPH_ROWH  equ 16                ; row pitch inside a group
CPH_R0Y   equ 18                ; Bright glyph top
CPH_R1Y   equ CPH_R0Y + CPH_ROWH        ; 34: Dark
CPH_R2Y   equ CPH_R1Y + CPH_ROWH        ; 50: Color (SPEC.md 76.12)
%ifdef KERN_BIG
CPH_R3Y   equ CPH_R2Y + CPH_ROWH        ; 66: Windows (SPEC.md 76.14.10)
CPH_H2Y   equ 86                ; 'Window Animations' heading text row
CPH_A0Y   equ 98                ; On glyph top
CPH_A1Y   equ CPH_A0Y + CPH_ROWH        ; 114: Off; + 12px = 126, inside
%else                           ; no Color or Windows row on kern_small
CPH_H2Y   equ 70                ; 'Window Animations' heading text row
CPH_A0Y   equ 80                ; On glyph top
CPH_A1Y   equ CPH_A0Y + CPH_ROWH        ; 96: Off
%endif
                                ; CP_CH (132). The two-line caption that used
                                ; to sit under this is what the third theme
                                ; row is drawn in - the page had no other room
                                ; and SPEC.md 76.4's argument for the caption
                                ; was always the weaker of the two - and the
                                ; FOURTH took the Screen Saver button's band,
                                ; which moved to the right-hand column

; ...and its hit bands, contiguous WITHIN a group and dead BETWEEN them: a
; click in the gap belongs to neither group, where the Scheduler page's two
; bands can be contiguous because it has only one group to be in.
CPH_B0Y1  equ CPH_R0Y - 4                   ; 14: theme row 0 top
CPH_B0Y2  equ CPH_R0Y + CP_GW + 1           ; 31: ...bottom = row 1 top - 1
CPH_B1Y2  equ CPH_R1Y + CP_GW + 1           ; 47: theme row 1 bottom
CPH_B2Y2  equ CPH_R2Y + CP_GW + 1           ; 63: theme row 2 bottom
%ifdef KERN_BIG
CPH_B3Y2  equ CPH_R3Y + CP_GW + 1           ; 79: theme row 3 bottom
%endif
CPH_A0Y1  equ CPH_A0Y - 4                   ; 94 (kern_small 76): anim row 0 top
CPH_A0Y2  equ CPH_A0Y + CP_GW + 1           ; 111 (93): ...bottom
CPH_A1Y2  equ CPH_A1Y + CP_GW + 1           ; 127 (109): anim row 1 bottom

; ...and the SCREEN SAVER button (SPEC.md 79.7), in the RIGHT-HAND column
; beside the animation group (SPEC.md 76.14.10): it stood under both groups
; until the Windows row took that band, and the animation labels - 'On',
; 'Off' - leave the right of the pane empty. It is a BUTTON and not a third
; group because what is behind it is four checkboxes and two numbers, which is
; a window's worth (SPEC.md 79.7) - the same call HDD.DRV's page makes for its
; disk tool and ETHER.DRV's for its addresses (SPEC.md 52.2, 72.7).
; It sits in the pane's bottom-right CORNER, one margin in from both edges:
; level with 'On' it floated, a button with nothing under it beside a group
; that runs on below it. Its left edge is Customize's (CPH_CZX), so the two
; buttons make one right-hand column.
CPH_BTW   equ 104                           ; 'Screen Saver' is 96px of glyph
CPH_BTH   equ 16
CPH_BTM   equ 6                             ; the corner margin, both edges
CPH_BTX   equ CP_PRGT + 1 - CPH_BTM - CPH_BTW   ; 112
CPH_BTY   equ CP_CH - CPH_BTM - CPH_BTH         ; 110
CPH_CSAVE equ 7                             ; its control id: 1..4 are the
                                            ; theme rows and 5..6 the zoom's

%if CPH_BTY + CPH_BTH > CP_CH || CPH_A1Y + CP_GW > CP_CH
%error "ctrl: the Theme page runs past its pane - see SPEC.md 76.4"
%endif
%if CPH_BTX + CPH_BTW - 1 > CP_PRGT
%error "ctrl: the Screen Saver button runs past the pane's right edge"
%endif

; ...and CUSTOMIZE..., ON THE COLOR ROW ITSELF rather than a row of its own
; (SPEC.md 76.14): the pane has no room left below CPH_A1Y2 (the Screen Saver
; button already takes it), and the task this row's label leaves 150px of a
; 222px pane unused is the one place a fourth control fits without moving
; anything else. It OVERLAPS the theme group's Y band (CPH_B0Y1..CPH_B3Y2),
; so cp_thm_click tests this rect FIRST, exactly as it already tests the
; Screen Saver button's before falling into the band logic that ignores X.
CPH_CZX   equ 112                           ; clear of 'Color''s label at
                                            ; CP_PLX (22) plus five glyphs
CPH_CZY   equ CPH_R2Y - 2                   ; 48: centred on the Color row's
                                            ; 12px glyph band (50..61)
CPH_CZW   equ 104                           ; 'Customize...' is 96px of glyph
CPH_CZH   equ 16
CPH_CCUST equ 8                             ; 7 is the Screen Saver's

%if CPH_CZX + CPH_CZW > CP_CW - CP_RX
%error "ctrl: the Customize button runs past the Theme page's pane"
%endif

%endif

; --- radio hit bands, pane-relative y: generous, contiguous ------------------
CP_B0Y1   equ CP_PR0Y - 4                     ; 22: row 0 (Pre-emptive) top
CP_B0Y2   equ CP_PR0Y + CP_GW + 3             ; 41: row 0 bottom = row 1 top-1
CP_B1Y2   equ CP_PR0Y + CP_PROWH + CP_GW + 3  ; 61: row 1 (Cooperative) bottom

; CP_SKIPNC1 - jc rel8 over ONE byte, where CF = 0 is PROVED: SKIPCY1's
; mirror (kernel.asm's SKIP bytes), never taken, writing nothing
%macro CP_SKIPNC1 0
    db 0x72
%endmacro

; --- CPXK / CPXC - the panel image's own way back into the kernel -----------
; A kernel routine only this image calls needs no resident shim: `CPXK x` is a
; five-byte far hop into the near .text routine x, `CPXC x` the same into a
; near .cold one, through cp_kgo / cp_cgo below (fdlg.inc's fdx_go and
; extmod.inc's exk_go, one image along). Five bytes is what the far call to
; the shim was, so the sites cost nothing and every shim they replace is four
; resident bytes back (kernel size pass 13); the price is the device, once,
; and ~300 cycles a hop on paths that are a click or a page paint.
%macro CPXK 1
    call cp_kgo
    dw %1
%endmacro
%macro CPXC 1
    call cp_cgo
    dw %1
%endmacro
; ...and CPWF, the wide face's forward (SPEC.md 135.4): at the head of each far
; entry the wide face takes, `call cp_wfwd / db CWV_*` - three bytes, and the
; compact face's cost is cp_wfwd's one compare (kern_big's alone)
%macro CPWF 1
    call cp_wfwd
    db %1
%endmacro
; ...and CPXN, a plain near call to a routine os88ui.inc assembles INTO this
; image (OS88UI_KGLYPH): tools/os88ovlchk.py files that file as `.cold` on
; both kernels, so the call is written through %1, which that scan does not
; read - fdlg.inc's FDX/FDENT idiom
%macro CPXN 1
    call %1
%endmacro
%macro CPXF 1                   ; ...and the FAR-bodied one (a `retf`): this
    push cs                     ; image's vid_switch and dock_apply, whose
    call %1                     ; boot copies drv_boot far-calls (KSW_SECT)
%endmacro
section .text


; --- window template: {x, y, w, h, title, paint, onkey, onclick} words -------
; Content is CP_CW x CP_CH (318x132). The onkey word was 0 for the panel's
; whole life - it is mouse-only, every control on the five static pages being
; a radio, a check box or a button - until SPEC.md 31.9.2 gave a DRIVER's page
; a typed field (SPEC.md 62.9.15) on kern_big; the Keyboard page's sample
; (SPEC.md 31.16) made it non-zero on both kernels.
; The callbacks are the RESIDENT `.cold` entries below, NEAR procs there:
; wm_pkgcall dispatches a kernel window into the cold segment (SPEC.md 2.6.3).
CP_TX     equ 160               ; the template's frame: SPEC.md 31.1's window.
CP_TY     equ 130               ; Named, because the wide face (SPEC.md
CP_TW     equ 320               ; 135.2) writes its own size here at an open
CP_TH     equ 151               ; and puts these back at its close
cp_tpl:     dw CP_TX, CP_TY, CP_TW, CP_TH, cp_ttl, cp_cls
cp_cls:     dw cp_cls_end - cp_cls, 0   ; its CLASS (SPEC.md 11.104)
            dw cpf_cp_paint, cpf_cp_onkey, cpf_cp_onclick
            dw 0, 0, 0              ; About, wake, close
            dw cpf_cp_onup          ; the release, a COLD offset (2.6.3)
%ifdef KERN_BIG
            dw 0, 0, 0, 0           ; resize notice, right click, negotiator,
            dw cpf_cp_ondrag        ; timer - and the drag (SPEC.md 13.8.2)
%endif
cp_cls_end:

; -----------------------------------------------------------------------------
; cp_kinit - KD_INIT (SPEC.md 29.3): install the panel's extra edges
; in:  BX = window, DI = 0 (stateless), SI = record; UI task, no lock, the
;      window is not yet visible
; out: nothing; preserves all registers
;
; The panel had no init proc at all - a stateless task-less singleton needs
; none - and it has one now for the two words wm_create does not copy:
; W_ONMOUSEUP and W_ONDRAG are not template words (SPEC.md 13.7/13.8.2), for
; the reason the template is eight words and growing it would read one past
; every existing package's.
;
; **BOTH KERNELS INSTALL THE RELEASE** (SPEC.md 13.8.4). W_ONMOUSEUP is in
; kern_small's window record too (WIN_SIZE 28 includes it), and a DRIVER's
; page acts on the release now - so a panel without the edge is a Hard Drive
; page whose Mount, Format and Install do nothing at all, and the same of
; ETHER's Renew and Set Up and os88net's Connect. W_ONDRAG is kern_big's alone
; (SPEC.md 13.8.2), and so is the arm cleared below: kern_small's release
; forwards DSV_CPUP and spends no arm of its own.
;
; It is also where the arm is cleared, because a panel that was closed
; mid-gesture would otherwise leave one armed for the NEXT one to fire - and
; unlike the file dialog this window is an INSTANCE that can be closed from
; the dock, the bar and its own close box.
; -----------------------------------------------------------------------------
; **IT IS GONE, and the clearing is CTRL.DRV's own** (SPEC.md 135.2): every
; launch of KIND_CTRL is cp_open_x's, which calls the image's CPG_OPEN before
; app_launch to choose the face, and that op clears [cp_down] and the arm
; first - nothing between it and the window being shown can arm anything.
; That moved thirteen resident bytes into the image, which is what pays for
; the wide face's row (kern_emu had 28 left in its rung).
cp_kinit    equ 0               ; (the release and the drag are cp_cls's
                                ; slots, SPEC.md 11.104 - and kern_small, with
                                ; nothing else to do, never had a KD_INIT)
cp_ttl:     db 'Control Panel', 0
cp_sname:   db 'Control', 0     ; KD_NAME: fits the memory view's 7-char
                                ; NAME column, which is the tighter of the two

; Deferred-repaint flag, drained by ui_task step 3 (SPEC.md 13/31.2). Inline
; .text data, not .bss, so it is initialised on disk and needs no cp_init -
; the osapi_seed trick from kernel.asm.
cp_dirty:   db 0                ; 1 = the mode changed, repaint everything -
                                ; 0 or 1 ONLY: ui_task tests it with `shr`
cp_wdirty:  db 0                ; 1 = a setting changed and SYSTEM.CFG is owed
                                ; a write. Deferred to the panel's teardown
                                ; (cp_flush_close) rather than taken on the
                                ; click, so a session of fiddling costs ONE
                                ; floppy write instead of one per click.
                                ;
                                ; **SETTING THIS IS ALL A PAGE MAY DO**, and
                                ; all a DRIVER's page may do either - the
                                ; hard disk's Mount was the last exception and
                                ; is gone (SPEC.md 31.8/51.9). Nothing outside
                                ; cp_flush_close_x calls cp_flush_x, and there
                                ; is no longer a .text thunk to call it
                                ; through. A SYSTEM.CFG write is 2+ SECONDS of
                                ; frozen UI on the floor machine (mount, data,
                                ; FAT, directory, FAT, remount, all under the
                                ; gfx lock with the cursor stopped), landing
                                ; in the middle of a click. Every setting
                                ; added since has looked like the exception
                                ; and none has been one: what the setting DOES
                                ; already happens on the spot, and only the
                                ; RECORD of it waits.
                                ; .text and not .bss, like everything else
                                ; here: the initialiser is the boot answer,
                                ; written down as a decision
%if cp_wdirty - cp_dirty != 1
%error "ctrl: cp_repost sets [cp_dirty] and [cp_wdirty] with one word store"
%endif
cp_dsave:   db 0                ; the last SYSTEM.CFG write: 0 = fine, 1 =
                                ; wrong disk in A:, 2 = the write failed. Said
                                ; as a TOAST at the moment it happens (SPEC.md
                                ; 60.6) rather than carried to a page caption
                                ; to be found next session; what is left of
                                ; its old job is telling cp_flush_close_x
                                ; whether to keep [cp_wdirty] and retry
%ifdef OS88_DRIVERS
cp_fdbsd:   db 0                ; the Reads row changed (SPEC.md 31.14): byte
                                ; 509 is owed and a Cylinder pick is tested.
                                ; RESIDENT, beside [cp_wdirty], because it is
                                ; owed exactly as long as that is: in the
                                ; module's image a failed save dropped it
                                ; with the image, and the retry [cp_wdirty]
                                ; promises wrote SYSTEM.CFG and neither
%endif

; The selected item, as a RECORD index into cp_items - never as a position in
; the drawn list (SPEC.md 31.10.1). That distinction is what lets a hidden row
; sit anywhere in the table, and it is why ui.inc and drv_boot may keep saying
; CP_ITIME and CP_IDRV: those name pages, and a page does not move because
; another one is not being shown. Inline .text data for the same reason as the
; rest; 0 = Scheduler is the boot selection, so the panel opens on it.
cp_sel:     db 0
%ifdef DOCK_OPT
cp_ltop:    db 0                ; the first LIST ordinal shown (SPEC.md 31.1.5)
cp_lsel:    db 0FFh             ; ...and the selection the list last showed,
                                ; so a [cp_sel] set from OUTSIDE the panel
                                ; (the clock, drv_notice) scrolls into view
                                ; and a user's own scroll is never undone
%endif
cp_dtop:    db 0                ; the FIRST DRIVER ROW SHOWN (SPEC.md 31.1.1).
                                ; The Drivers pane fits CP_DVIS rows and
                                ; drv_tab has more, so the list scrolls; this
                                ; is where the window into it starts. Inline
                                ; .text data for the same reason [cp_sel] is
%ifdef OS88_DRIVERS
cp_dview:   db 0                ; 1 = the Drivers page is showing its PORTS
                                ; view (SPEC.md 31.15). Back to the list on
                                ; every page change; across a close it is
                                ; kept, as [cp_dtop] is - a reset in cp_open_x
                                ; would be five bytes of .cold for it
%endif

%ifdef KERN_BIG
; --- SPEC.md 13.8.3: the panel acts on the RELEASE ---------------------------
; THE FIVE PAGE LADDERS ARE THE HIT TEST. Splitting each into a hit and an act
; would be five SECOND descriptions of geometry that then have to agree with
; five painters - the drift fm_hit discipline exists to stop, reintroduced by
; the fix for it. So a ladder is RUN to identify: [cp_probe] makes every
; action site report its id and return instead of acting, and the same ladder
; run with the flag clear does the thing. Which of THREE a pass is, HDD.DRV's
; own [hd_pgpr] exactly (SPEC.md 13.8.4):
;
;   0  act - the release, once it knows the pointer is still on the control
;   1  identify only - the drag, and the release's own hit test
;   2  the PRESS: a row or a field still SELECTS (a safe prefix action keeps
;      the press, SPEC.md 13.6) while a button only reports its id
;
; That third mode is why cp_ctl takes an id of 0: it is what a site that is
; not an armable control passes, and it is the only thing that can tell the
; two species apart inside one ladder. Without it the Display page's adapter
; rows and the Date/Time page's field rows - the two sites that keep the
; press - moved the selection on every DRAG packet and again on the release,
; from inside a pass whose whole contract is that it acts on nothing.
;
; Inline .text data with the rest of this block, and for the same reason - the
; module's own image is loaded and dropped, so nothing that must survive a
; drop can live in it.
cp_probe:   db 0                ; 0 = act, 1 = identify only, 2 = the press
cp_ctlid:   db 0                ; ...and what the ladder resolved to (0 = none)
cp_down:    db 0                ; which control is DRAWN pressed (0 = none).
                                ; cp_setdown is its one writer and the six
                                ; glyph sites and three button sites its
                                ; readers, so a repaint arriving mid-gesture
                                ; draws the held control held
%endif

; --- item table: one 6-byte record per panel item (SPEC.md 31.1) ------------
; The TABLE is in CTRL.DRV's image, below (SPEC.md 31.1, 2.8.6): every reader
; of it is a module body, so it is read [cs:] and stages its name.
; The PAINT and CLICK procs are reached through cp_item_paint/cp_item_click
; and nothing else, and those two bank every register (kentm_bp) round the
; call - so a page proc banks NOTHING of its own and may leave any register
; changed (driver size pass 2: it was a second bank per page, ~120 cycles and
; 2 to 5 bytes each). The CONTROLS painters are cp_ctlgroup's and keep theirs.
CP_I_NAME   equ 0               ; -> list name, ASCIIZ, IN THE IMAGE
CP_I_PAINT  equ 2               ; -> page paint proc (in DI/BP = pane origin)
CP_I_CLICK  equ 4               ; -> page click proc (in DI/BP, CX/DX = rel)
%ifdef KERN_BIG
CP_I_CTLS   equ 6               ; -> the page's CONTROLS painter, cp_ctlgroup's
CP_ISTRIDE  equ 8               ;    (SPEC.md 31.1.3): kern_big's press states
%else
CP_ISTRIDE  equ 6
%endif

; CPITEM name, paint, click, controls - one record; the fourth word is only
; assembled where cp_ctlgroup is (kern_big)
%macro CPITEM 4
    dw %1, %2, %3
%ifdef KERN_BIG
    dw %4
%endif
%endmacro

CP_ITIME  equ 1                 ; the Date/Time item: ui.inc selects it by
                                ; name when the menu bar clock is clicked
                                ; (SPEC.md 12.1/31.5)
; ...and the ones below it SHIFT when the Drivers row is not there
; (SPEC.md 51.0). An index into cp_items is what [cp_sel] holds, so every
; number after the gap has to move with it - written out per arm rather than
; derived, because deriving it would hide exactly the fact that makes it
; fragile: these are POSITIONS in a table one %ifdef above, and the two must
; be read together.
%ifdef OS88_DRIVERS
CP_IDRV   equ 2                 ; ...and the Drivers item, which drv_notice
                                ; opens the panel on when a driver did not
                                ; load at boot (SPEC.md 51.3)
CP_IVID   equ 3                 ; ...and Display, the one row that is HIDDEN
                                ; on a machine with a single adapter (SPEC.md
                                ; 39.11.1). vid_probe_avail names it by this
                                ; rather than by "the last one", which is what
                                ; frees the order above
CP_ISND   equ 4                 ; ...and Sound, the tone tier's route (34.8)
%ifdef OS88_THEME
CP_ITHM   equ 5                 ; ...and Theme (SPEC.md 76.4)
%endif
%ifdef KERN_BIG
%define WAL_PAGE                ; the wide face's page (SPEC.md 136.7, D8)
CP_IWAL   equ 6                 ; ...and Wallpaper (SPEC.md 136.8.1): between
CP_IDOCK  equ 7                 ; Theme and Dock, as the mockups have it, so
CP_IFDD   equ 8                 ; Dock and Floppy are one later on this build
%else
%ifdef DOCK_OPT
CP_IDOCK  equ 6                 ; ...and Dock (SPEC.md 31.13)
%endif
CP_IFDD   equ 7
%endif
                                ; ...and Floppy (SPEC.md 31.14) - the
                                ; table is in the image, so a host tool that
                                ; wants the record reads this equate rather
                                ; than the table (tests/fddpage.py)
%else
CP_IVID   equ 2                 ; no Drivers row: Display and Sound move up
CP_ISND   equ 3
%ifdef OS88_THEME
CP_ITHM   equ 4
%endif
%endif

%ifdef OS88_DRIVERS
CP_IBAK   equ CP_ITEMS - 1      ; Backup appends after Keyboard (SPEC.md 31.17)
CP_IKEY   equ CP_ITEMS - 2      ; Keyboard appends without renumbering peers
%else
CP_IKEY   equ CP_ITEMS - 1      ; Keyboard appends without renumbering peers
%endif

; How many static rows the list is showing RIGHT NOW - CP_ITEMS, or one fewer
; when the Display page is hidden. It is the boundary between a static row and
; a driver's (SPEC.md 31.9), so every site that used to compare against
; CP_ITEMS reads this instead, and there is exactly one place that writes it:
; vid_probe_avail, which is also the only thing that could ever answer the
; question (SPEC.md 39.11.1). [vid_avail] is fixed for the life of the
; machine, so this is written once at boot and read for ever after - and on
; kern_big drv_boot_x UNDOES the hide once, later in the same boot, on an
; identified PC1, whose one adapter still has a setting (SPEC.md 31.10.5).
;
; Initialised .text data, like cp_sel and cp_tsel - and the initialiser is the
; SAFE answer: a build whose probe never ran shows the page rather than losing
; a row of somebody else's.
cp_nst:   db CP_ITEMS

; ...and WHICH of them are not shown: bit n = static record n is hidden. One
; byte for the first eight records. Later records are always visible: shifting
; the byte by their index yields zero. Display is the sole hideable page,
; and the assertion beside cp_items keeps its index inside this bitmap.
;
; It is the reason cp_items has no ordering rule any more. [cp_nst] alone
; could only ever say HOW MANY rows are shown, which is enough to draw a
; shorter list and not enough to say WHICH row a drawn one is; that gap is
; exactly what forced the hidden row to be last. Written once, beside
; [cp_nst], by the same single writer (and the same PC1 exception).
cp_hide:  db 0

; THE PANE HAS ROOM FOR NINE ROWS: row i's bar runs
; CP_I0Y + i*CP_IROWH .. + CP_IBH - 1, so row 8 ends at 129 inside a content
; box 132 tall and row 9 would run through the bottom border onto the
; desktop. Six static items plus the THREE drivers that publish a page
; (SPEC.md 31.9 - the hard disk's, the debug monitor's and the network link's;
; the sound driver publishes none) is exactly nine. The count was two until
; NET.DRV (docs/plans/completed/NET-PLAN.md), and growing this constant is what the guard
; below is FOR: it is a build-time %error, so the third page could not be
; added without the window being made to hold it. CP_ITEMS and not [cp_nst],
; because the guard has to hold on the machine that shows every row.
;
%ifdef DOCK_OPT
; ...AND IT SCROLLS NOW (SPEC.md 31.1.5), which is the answer this guard was
; always pointing at: the Dock row made the count ten.
%if CP_LVIS < 1 || CP_LAY + CP_LAH > CP_CH
%error "ctrl: the item list's arrows do not fit the pane (SPEC.md 31.1.5)"
%endif
%else
; A FOURTH page does not fit CGA (see CP_CH), so the answer then is a
; scrolling list rather than another 14 rows of window. kern_small has no
; Dock page (SPEC.md 30.5), so its list still fits unscrolled.
; The %error is beside cp_items, in the image: CP_ITEMS is known there.
%endif

; List names are at most 9 characters (72px): the selection bar ends at
; CP_IBX2 = 85 and the name starts at CP_IX = 6, so a tenth glyph would
; cross the divider. 'Scheduler' and 'Date/Time' are both exactly at it.

%ifdef OS88_THEME
; --- Theme page (SPEC.md 76.4) ----------------------------------------------
; Two radios, exactly the Scheduler page's shape: the chrome's two pens, and
; the ground the desktop is laid with. It changes no geometry and claims no
; memory, so the only thing a switch owes is a repaint - which is [cp_dirty],
; the flag that already means "every window has to be told".
; The page's name - its list row and its heading - and its own strings are
; in the image, at cp_modstr below (SPEC.md 31.9)
%endif

%ifdef OS88_DRIVERS
; --- Floppy page (SPEC.md 31.14), PANE-relative ------------------------------
; Five rows of one shape - a label, then a drop-down box - at a pitch of 18:
; the four units a machine can claim (SPEC.md 18.98), then the read bound.
; The box is the kernel's own popup menu (menu_popup) hung under a frame, so
; the page owns no list, no bank and no tracker: all of that is resident
; already, and the drop-down is 0 resident bytes.
CPF_R0Y   equ 20                ; row 0's box top
CPF_ROWH  equ 18                ; ...and the pitch
CPF_BH    equ 14                ; box height: an 8px caption, 3px each side
CPF_LX    equ CP_PMX + 2        ; label x
CPF_BX1   equ 76                ; box left: 'Drive A:' is 64px from 4
CPF_BX2   equ CPF_BX1 + 87      ; ...and right. 8 characters plus the arrow
CPF_CAPY  equ CPF_R0Y + 5*CPF_ROWH + 4  ; 114: the caption

; --- the Drivers page's Ports VIEW (SPEC.md 31.15), PANE-relative -----------
; The button that swaps to it sits on the heading row, right of 'Drivers' and
; above the first driver row's band at CP_DBY1 = 20. Then two rows of one
; shape - a label, a value box, and the list's own two arrow cells to step it.
CPD_PBX1  equ 148               ; the Ports / Back button
CPD_PBX2  equ CPD_PBX1 + 47
CPD_PBY1  equ 2
CPD_PBY2  equ CPD_PBY1 + 15
CP_DIDPORT equ DRV_MAX + 3      ; ...and its control id, above the arrows'
                                ; (SPEC.md 13.8.3: ids are per page)
CPP_R0Y   equ 24                ; row 0's box top, clear of the button
CPP_ROWH  equ 24                ; ...and the pitch
CPP_BH    equ CP_DSAH           ; box height = an arrow cell's, so they line up
CPP_LX    equ CP_PMX + 2        ; label x
CPP_BX1   equ 112               ; the value box: 'Network card:' is 104px
CPP_BX2   equ CPP_BX1 + 43      ; from 4. Four cells and 6px of air each side
CPP_AX1   equ CPP_BX2 + 4       ; the up cell...
CPP_AX2   equ CPP_AX1 + CP_DSW + 2  ; ...and the down cell
CPP_CAPY  equ CPP_R0Y + 2*CPP_ROWH + 6  ; 74: the two caption lines
%endif
%ifdef DOCK_OPT
; --- Dock page (SPEC.md 31.13), PANE-relative --------------------------------
; The Theme page's pitch and shape: a radio group, then a check box, then one
; caption line. On BOTH builds - the strip moves and hides on kern_small too,
; it only forgets at a reboot there, SYSTEM.CFG not being read (SPEC.md 51.0).
CPK_ROWH  equ 16
CPK_R0Y   equ 18                ; Bottom glyph top
CPK_R1Y   equ CPK_R0Y + CPK_ROWH        ; 34: Left
CPK_R2Y   equ CPK_R1Y + CPK_ROWH        ; 50: Right
CPK_AY    equ 74                ; Auto-hide check box glyph top
CPK_B0Y1  equ CPK_R0Y - 4               ; 14: the group's first band top
CPK_B0Y2  equ CPK_R0Y + CP_GW + 1       ; 31
CPK_B1Y2  equ CPK_R1Y + CP_GW + 1       ; 47
CPK_B2Y2  equ CPK_R2Y + CP_GW + 1       ; 63
CPK_AY1   equ CPK_AY - 4                ; 70: the check box's band - and the
CPK_AY2   equ CPK_AY + CP_GW + 3        ; 89  gap above it is dead (76.4's rule)
%endif

; --- Display page (SPEC.md 31.10/39.11) --------------------------------------
; One radio row per adapter the machine actually HAS, and a button that moves
; the machine onto the selected one. The rows are the ADAPTERS, not the modes
; the kernel could theoretically set: each adapter has exactly one graphics
; mode here (SPEC.md 39), so naming the resolution beside it is a description
; rather than a second choice.
;
; The names are indexed by VID_* and so is everything else on this page - the
; kernel's own enum is the row order, which is what keeps the label, the dot,
; the click and vid_switch from ever disagreeing about which row is which.

%ifdef KERN_BIG
; The DESKTOP line (SPEC.md 31.1.4): one row of three radios under the button.
; ONE choice and not two controls - a single display has no layout, so a
; checkbox plus a direction would carry a fourth state that means nothing.
;
; It is not drawn at all on a machine vid_dual_ok refuses, which is SPEC.md
; 31.10.1's own answer one level down: that page stopped being drawn on a
; single-adapter machine rather than carrying a caption apologising for
; itself, and a permanently greyed control here would have to displace the
; Set Primary button's caption on the one page where that button is the main
; control - the caption being the page's ONE line, and the whole of what
; SPEC.md 31.10.3 spent to put a label on this row.
;
; The row is LABELLED (SPEC.md 31.10.3), because 'Single / Right / Below' names
; three arrangements of something the row never said the name of - and the one
; other place in the panel where a control's subject is not obvious from its
; own words is the page heading, which is a label in exactly this position.
; The colon is what says it belongs to the row under it rather than being a
; fourth thing on the page.
; (the label, the three radio names and their table are in the image, at
; cp_modstr below; CPV_DESKN is measured off the label there, beside it)
%endif

; Display page geometry, PANE-relative. The Sound page's tighter 16px row
; pitch rather than the two-row pages' 20, because three adapter rows, a
; button, SPEC.md 31.1.4's desktop row and its label and a caption all have
; to fit CP_CH - and the %if guards below are what say so rather than a
; comment claiming it. Of 132 rows: adapters at 20/36/52, button 72..89,
; desktop label 94..101, desktop row 106..117, caption 122..129.
CPV_R0Y   equ 20                ; row 0 glyph top
%ifdef VID_EXT
CPV_NROWS equ 4                 ; a VGA, a VESA and a mono card: FOUR rows
CPV_ROWH  equ 12                ; (SPEC.md 120.6), at 20, 32, 44, 56 - an 8px
                                ; glyph and four of gap, in the same band
%else
CPV_NROWS equ 3                 ; THREE is the most any machine has: VGA and
CPV_ROWH  equ 16                ; EGA are mutually exclusive at detection
%endif                          ; (rows at 20, 36, 52)
CPV_BTNX  equ CP_PMX            ; the Set Primary button, under the rows
CPV_BTNY  equ 72
CPV_BTNW  equ 100               ; 'Set Primary' is 11 glyphs = 88px, and
                                ; os88ui_btn centres it, so the box keeps the
                                ; 6px each side the 116/104 pair had
CPV_BTNH  equ 18
CPV_MLY   equ 94                ; SPEC.md 31.10.3's label for the desktop row.
                                ; It is NOT a control and has no hit band -
                                ; CPV_MB1 starts below it, so a press here
                                ; falls through rather than picking a radio
                                ; out of an x that means nothing
CPV_MY    equ 106               ; SPEC.md 31.1.4's desktop row: glyph top
CPV_MSTEP equ 74                ; ...and its radio pitch, so the hit test is
                                ; one divide like the adapter rows'. Glyphs at
                                ; 4/78/152, labels at 22/96/170, and the last
                                ; label ends at 210 inside a CP_PRGT of 221
CPV_CAPY  equ 122               ; caption row, LAST as it is on every page -
                                ; which is why the label went above it rather
                                ; than below (the caption was 96, then 112)
CPV_P1Y   equ CPV_CAPY - CP_PLDY ; PC1 radios replace the caption (31.10.5)
CPV_P1X0  equ CP_PGX
CPV_P1X1  equ 90
CPV_P1HIT equ CPV_P1X1 - 4
%if CPV_CAPY + 8 > CP_CH
%error "ctrl: the Display page's caption runs past the pane (SPEC.md 31.1.4)"
%endif
%if CPV_MLY + 8 > CPV_MY
%error "ctrl: the Display page's desktop label runs into its radios (31.10.3)"
%endif
                                ; (the desktop label's own width guard travels
                                ; with CPV_DESKN, which is measured off the
                                ; string and so lives in the image now)
%if CP_PLX + 2*CPV_MSTEP + 5*8 > CP_PRGT
%error "ctrl: the Display page's desktop radios run past the pane"
%endif
; Row hit bands: generous and contiguous, like every other page's (31.2). The
; bands are laid out for THREE rows whatever the machine has - a row that is
; not drawn is refused by cp_vid_row, not by the geometry.
CPV_B0Y1  equ CPV_R0Y - 4                   ; 16: row 0 top
CPV_BROWH equ CPV_ROWH                      ; ...and one band per row pitch
CPV_B2Y2  equ CPV_R0Y + (CPV_NROWS-1)*CPV_ROWH + CP_GW - 1   ; the last row's bottom
; ...and the button's, which must start below them
CPV_BB1   equ CPV_BTNY - 4
CPV_BB2   equ CPV_BTNY + CPV_BTNH + 3
; ...and the desktop row's, which must start below THAT and below SPEC.md
; 31.10.3's label: generous and contiguous like every other band on the page
; (SPEC.md 31.2), so a press between two radios lands on one of them rather
; than on nothing - but a press on the LABEL lands on nothing, because a
; label is not a control and its x carries no radio.
CPV_MB1   equ CPV_MLY + 8
CPV_MB2   equ CPV_MY + CP_GW + 3
%if CPV_P1Y + CP_GW > CP_CH || CPV_P1Y - 2 < CPV_MY + CP_GW
%error "ctrl: the PC1 row must fit below the desktop-extension controls"
%endif
%if CPV_P1Y - 2 > CPV_MB2 || CPV_P1Y + CP_GW - 1 <= CPV_MB2
%error "ctrl: cp_vid_click hands the PC1 band's top to the desktop row's band"
%endif
%if CPV_MB1 <= CPV_BB2
%error "ctrl: the Display page's desktop band overlaps the button's"
%endif
%if CPV_MB1 > CPV_MY
%error "ctrl: the Display page's desktop band starts below its own glyphs"
%endif
%ifdef KERN_BIG
; SPEC.md 31.10.4's Force Color box, on the Set Primary button's own row and
; to its right: the page has no row left for it on a VGA beside a Hercules.
; Its band is the button's y range from CPV_FCB rightward, so the four columns
; between the two are nothing.
CPV_FCX   equ CPV_BTNX + CPV_BTNW + 8       ; 110: glyph left
CPV_FCY   equ CPV_BTNY + (CPV_BTNH - CP_GW) / 2 ; 75: glyph top, centred
CPV_FCB   equ CPV_FCX - 4                   ; 106: the band's left edge
CPV_FCLX  equ CPV_FCX + 18                  ; 128: label left, CP_PLX's gap
%if CPV_FCLX + 11*8 - 1 > CP_PRGT
%error "ctrl: 'Force Color' runs past the Display page's pane (SPEC.md 31.10.4)"
%endif
%endif

; --- Date/Time page (SPEC.md 31.5/37) ----------------------------------------

; --- Drivers page (SPEC.md 31.6/51) ------------------------------------------
; One row per drv_tab row: a checkbox, the driver's name, and - in the caption
; - what the last load attempt actually answered. The click loads or unloads
; ON THE SPOT and marks SYSTEM.CFG owed for the panel's close (SPEC.md 31.8),
; so the box is never a promise about the next boot: what it shows is what is
; running right now.
; Both 27 characters, which is the pane's limit: 222px of pane less CP_PMX,
; and font_str clips to the SCREEN and not to the pane (SPEC.md 5). The one
; string these replace was THIRTY, and painted through the window's right
; border into the desktop - invisibly, because until cp_drv_cap existed the
; caption was only ever drawn by a driver tick.
; OUTCOME, CAUSE - and one string per CAUSE. A message that says only that
; something failed sends the reader looking, and the two causes here want
; opposite things done about them: one is the user's disk and one is the
; disk's own answer.
;
; The SUBJECT is what these gave up when the strip moved into the clock's
; field and TOAST_MAX became 23 (SPEC.md 59.8): they read
; `Settings not saved: wrong disk in A:` while the bar had 50 cells to say it
; in. It is the right word to lose of the three - the panel the user just
; closed is the subject, and it was the only thing on screen - where dropping
; the cause would leave a message that cannot be acted on. The success line
; keeps it, being short enough to.
;
; `No Sys in A:` rather than `need disk A:`, because the two are not the same
; refusal and only one of them is this one: there IS a disk in the drive - the
; user has been working off it - and what it is not is the SYSTEM disk
; (drv_cfg_save asks dskw_stat for KERNEL.SYS, SPEC.md 51.5.1). `need disk`
; reads as an empty drive and sends the reader to look at the light.
; The line itself is CTRL.DRV's, beside cp_flush_x (kernel size pass 16):
; its letter is copied in from [cp_s_nodrv], which dsk_bootltr stamps and
; which stays resident for the panel's OPEN refusal below.
; ...and the other two verdicts, `Settings Saved` and `Not saved: disk error`,
; are CTRL.DRV's own lines beside cp_flush_x, which is the only thing that
; says any of the three. SUCCESS gets a message of its own - a save is a thing
; the user asked for and waited seconds of floppy for, so silence is the wrong
; report. It only fires when [cp_wdirty] was set, because that is what
; cp_flush_close_x gates on: closing a panel nobody changed says nothing.

; ...and the other end of the same conversation (SPEC.md 2.8.4): the panel's
; own code is a file on the system disk now, so OPENING it can fail for the
; same reason SAVING it can. It says the DISK and the DRIVE both, which is
; what the 24-cell field will just carry: the disk because that is what is
; wanted, and the letter because the load looks on exactly one volume -
; [dsk_bootvol] - and telling the user which one is the difference between a
; message they can act on and one they have to guess at.
;
; **IT USED TO NAME ITS SUBJECT AND NO LONGER CAN**, which is a change worth
; explaining rather than quietly making. It read `Panel Needs Sys Disk A:`,
; and the argument for the word `Panel` was that there is nothing on screen to
; infer the subject from - the panel never opened. There are TWO subjects now:
; the panel's own image (mod_need, SPEC.md 2.8) and SAVER.DRV behind the
; Screen Saver button (SPEC.md 79.7), and the second one fails with the panel
; plainly open and the button plainly just clicked. One message that names the
; wrong subject is worse than one that names none - which is this string's own
; argument about the drive letter, turned round - and what BOTH readers
; actually need is identical: put the system disk in that drive. A second
; string and a second table slot would have been 26 bytes of an image rung
; with 27 in it (docs/KERNEL-MEMORY.md), so this is also the affordable
; answer, and it is the right one first.
TOASTRUN cp_s_noload
             db 'Needs Sys Disk '
cp_s_nodrv:  db 'A:', 0         ; stamped by dsk_bootltr (SPEC.md 52.10.3)
TOASTEND
cp_opentab: dw 0, cp_s_noload
CP_NOPEN  equ 2

; --- Sound page (SPEC.md 31.7/34.8) ------------------------------------------
; The three row labels are FIXED and name TIERS, not whatever a driver called
; itself. The row used to be labelled from the driver's own DSV_NAME, which on
; a Sound Blaster read 'Sound Blaster' with the DSP tier up and 'AdLib' with it
; down - the label moved as the setting moved, so the one control on the page
; could not be read as a choice between two things.

; Date/Time geometry, PANE-relative: the date row above the time row, the
; +/- buttons in their own column to the right of both, and the clock's two
; display options below (SPEC.md 31.5/37).
CPT_FX    equ 8                 ; field text left x
CPT_DY    equ 26                ; date row text top
CPT_TY    equ 48                ; time row text top
CPT_MONW  equ 24                ; 'Mmm' field width
CPT_NUMW  equ 16                ; 'DD' / 'HH' field width
CPT_YRW   equ 32                ; 'YYYY' field width
CPT_BX    equ 150               ; button column left
CPT_BW    equ 28                ; button size
CPT_BH    equ 18
CPT_BUY   equ 22                ; '+' button top
CPT_BDY   equ 44                ; '-' button top
CPT_O0Y   equ 68                ; option row 0 glyph top ('12-hour clock')
CPT_O1Y   equ 84                ; option row 1 glyph top ('Seconds in...')
CPT_CAP2Y equ 112               ; hardware-clock caption row

; Option hit bands: the whole pane width, generous and contiguous like the
; other pages' (SPEC.md 31.2), and starting BELOW the '-' button's band.
CPT_OB0Y1 equ CPT_O0Y - 4                   ; 64: row 0 top
CPT_OB0Y2 equ CPT_O1Y - 3                   ; 81: row 0 bottom = row 1 top-1
CPT_OB1Y2 equ CPT_O1Y + CP_GW + 3           ; 99: row 1 bottom

; The editable fields' table, cp_tflds, is in the image beside its two
; readers (cp_time_fld, cp_time_pick) - kernel size pass 8.

cp_tsel:  db 0                  ; selected field; initialised .text data like
                                ; cp_sel, so the panel stays boot-clean

; cp_list has JUST laid the whole pane's ground, so an unselected row's bar
; rect is already white and cp_listrow may skip its fill (SPEC.md 31.1.4).
; Set around cp_list's row loop and nowhere else: a selection that MOVES calls
; cp_listrow on its own, where the fill is the one write that takes a bar off.
cp_lfull: db 0

; Which ONE control cp_ctlpaint is redrawing, and whether the next control emit
; is it (SPEC.md 31.1.3). [cp_only] = 0 means "all of them", which is what every
; caller outside cp_ctlpaint leaves it at; [cp_skip] is ONE-SHOT - cp_dngly and
; cp_dnbtn arm it and cp_gemit/cp_bemit consume it - so a draw site with no
; pressed look at all (cp_vid_rows') cannot inherit a stale one.
cp_only:  db 0
cp_skip:  db 0
%if cp_skip - cp_only != 1
%error "ctrl: cp_skip must follow cp_only - one word store clears both"
%endif
; SPEC.md 31.5.1: is this draw a FULL one, or the once-a-second refresh? The
; tick changes digits and nothing else - the band's gaps, the two ':' and the
; selected field's black surround are all still on the glass from the last
; full draw - so an incremental pass draws seven opaque runs and NOTHING else.
; A byte rather than a register because cp_time_fld's AL and AH are already
; the field index and the field count.
CPT_FBOX  equ 2                 ; [cp_tfull]'s third value: draw MY OWN box,
                                ; whichever way round it goes (SPEC.md 31.5.3)
cp_tfull: db 0

; The Display page's PENDING adapter - which row the dot is on, not which
; adapter is running (that is [vid_kind], read live like every other page
; reads its subject). The two differ exactly between picking a row and
; pressing Activate, which is the whole reason the button exists.
;
; 0FFh = "follow the live one", and it has to be a sentinel rather than a
; kind: this is initialised .text data like cp_sel and cp_tsel above, so it
; is fixed at assembly time, and which adapter a machine boots on is not
; known until vid_detect has run. cp_vid_pick resolves it - and re-resolves
; it whenever it names something this machine cannot do, which is what makes
; the byte safe to keep across a switch.
cp_vsel:  db 0xFF
%ifdef KERN_BIG
; The page the resident tick gate passes (cp_tick_due_x): Date/Time's, the
; wide Display page's while its Test... counts down (SPEC.md 135.9.4), and a
; DRIVER's page record while that page publishes DSV_CPTICK (31.9.4) - which
; ui_task's clock step also reads as "tick at 9 Hz, not 1" (cp_tickset)
cp_tickp: db CP_ITIME
%endif

; Sound page geometry, PANE-relative. Three control rows at a tighter
; 16px pitch than the two-row pages (the page holds more), the Test
; button beside them, two caption rows at the bottom.
CPS_R0Y   equ 20                ; tone route row 0 glyph top (Speaker)
CPS_ROWH  equ 16                ; control row pitch
CPS_R1Y   equ CPS_R0Y + CPS_ROWH        ; 36: row 1 glyph top (AdLib)
CPS_CBY   equ CPS_R1Y + CPS_ROWH        ; 52: checkbox glyph top
CPS_BTNX  equ 150               ; Test button, pane-relative rect
CPS_BTNY  equ 20
CPS_BTNW  equ 52
CPS_BTNH  equ 16
CPS_CAP1Y equ 74                ; status caption row
CPS_CAP2Y equ 88                ; counters caption row
CPS_CAP2X equ 92                ; caption 1's second column (the clip note)
CPS_TESTN equ 8000              ; test clip length: 1 s at 8,000 Hz (the
                                ; recorder demo's length, SPEC.md 35);
                                ; staged in a verb-7 grant since Phase 4
                                ; brought the allocator (SPEC.md 34.6)
CPS_INC400 equ 3277             ; sweep phase increment: 400*65536/8000
CPS_INC800 equ 6554             ; 800*65536/8000
; hit bands: generous and contiguous like the Scheduler page's (31.2)
CPS_B0Y1  equ CPS_R0Y - 4               ; 16: route row 0 top
CPS_B0Y2  equ CPS_R0Y + CP_GW - 1       ; 31: row 0 bottom = row 1 top - 1
CPS_B1Y2  equ CPS_R1Y + CP_GW - 1       ; 47: route row 1 bottom
CPS_CBY2  equ CPS_CBY + CP_GW - 1       ; 63: checkbox band bottom
; =============================================================================
; The module image (SPEC.md 2.8, docs/plans/completed/ONDEMAND-PLAN.md 2)
;
; Everything above this line is DATA, in ordinary .text in the kernel's own
; segment, and it STAYS THERE - a module moves code and never data, which is
; what spares this file every string-staging question (SPEC.md 31.9's
; DSV_CPNAME trap) and lets every reference below stand unchanged.
;
; Everything below is `.modc`: cut out of kernel.bin by tools/os88mod.py,
; shipped as CTRL.DRV, and read into a heap claim when the panel is opened.
; It is `.cold` in every respect but its address - vstart=0, CS of its own,
; DS still KERNEL_SEG, out through the cw_* shims - which is precisely why it
; could leave. This module used to live in .fartext, copied down to a segment
; of its own at boot; SPEC.md 33 records why that was retired.
;
; WHY THE PANEL AND NOT SOMETHING WITH A NARROWER SEAM: it writes SYSTEM.CFG
; to the system disk when it CLOSES (SPEC.md 31.8/51.5.1), so every session
; that changes anything already requires that disk to be reachable. Loading
; the image asks for nothing the feature did not already ask for. That is the
; whole test (docs/plans/completed/ONDEMAND-PLAN.md 1) and it is about the user rather than
; about the code.
;
; TWO ROUTINES DO NOT GO, and both would otherwise force a load at a moment
; when there is no panel at all:
;
;   cp_tick_due_x  is called once a SECOND from ui_task, panel or no panel.
;   cp_drv_gone_x  is called from drv_release whenever a published driver
;                  detaches - which includes drv_shutdown at reboot, AFTER
;                  cp_flush_close has dropped this image. Loading it back to
;                  fix a byte on the way to a warm boot is not a thing to do.
;
; Both are self-contained and both stay in .cold, where they cost what they
; always cost. cp_drv_gone_x carries its own copy of cp_drv_item's five
; instructions rather than far-calling across the boundary for them.
; =============================================================================
; The entry indices, which are the image's ABI with its own thunks. They are
; here rather than beside those thunks because kernel.asm sizes CPFP's slot
; block from CP_NENT, and RESB wants a constant it has already seen.
%ifdef OS88_SHORTCUTS
CPE_SC      equ 0               ; THE SETTINGS CORE'S ONE ENTRY, and FIRST, so
CPE_B       equ 1               ; MOD_SETS's one-slot block arms exactly it off
%else                           ; a header it shares with MOD_CTRL (SPEC.md
CPE_B       equ 0               ; 2.8.7): mod_check arms the first CX entries
%endif
CPE_PAINT   equ CPE_B + 0
CPE_ONCLICK equ CPE_B + 1
CPE_FLUSH   equ CPE_B + 2
CPE_TICK    equ CPE_B + 3
CPE_ONUP    equ CPE_B + 4       ; SPEC.md 13.8.3's two edges. The RELEASE is on
%ifdef KERN_BIG                 ; both kernels - a driver's page acts on it
CPE_ONDRAG  equ CPE_B + 5       ; (SPEC.md 13.8.4) - and the drag and the KEY
CPE_ONKEY   equ CPE_B + 6       ; (SPEC.md 31.9.2) are kern_big's alone, so
%ifdef DOCK_OPT                 ; CP_NENT differs between the builds. Which is
CPE_DOCK_GEOM equ CPE_B + 7     ; safe because MOD_H_NENT is IN the header and
CPE_DRVUP   equ CPE_B + 8       ; mod_check compares it against the file it
CPE_DLG     equ CPE_B + 9       ; just read, so a CTRL.DRV with the wrong count
CPE_GATE    equ CPE_B + 10      ; is refused rather than dispatched into - and
%ifdef VID_EXT                  ; MOD_H_STAMP rejects one from another build.
CPE_VIDSW   equ CPE_B + 11      ; (CPE_VIDSW: the hibernate wake's way back
CP_NENT     equ CPE_B + 13      ; to the VGA, SPEC.md 120.13 - vid_switch
%else                           ; itself, which ends in its own retf)
CP_NENT     equ CPE_B + 12
%endif
%else                           ; CPE_DRVUP is OSAPI_DRV_USE's (SPEC.md 117.3)
CPE_DRVUP   equ CPE_B + 7       ; and CPE_DLG OSAPI_DRV_DLG's (51.10), both
CPE_DLG     equ CPE_B + 8       ; kern_big's alone: kern_small has no drivers -
%ifdef VID_EXT                  ; and CPE_GATE is the wide face's (SPEC.md
CP_NENT     equ CPE_B + 11      ; 135.4), which kern_small has none of
CPE_VIDSW   equ CP_NENT - 2     ; (the slot under CPE_SHUTDOWN, as above)
%else
CP_NENT     equ CPE_B + 10
%endif
%endif
%else
CPE_ONKEY   equ CPE_B + 5       ; Keyboard's sample is offered on small too
%ifdef DOCK_OPT
CPE_DOCK_GEOM equ CPE_B + 6
CP_NENT     equ CPE_B + 8
%else
CP_NENT     equ CPE_B + 7
%endif
%endif

CPE_SHUTDOWN equ CP_NENT - 1

section .modc                   ; the on-demand image starts HERE, at its own
                                ; offset 0, so the header below is the first
                                ; thing in the file
modc_hdr:
    dw 0x384F                   ; MOD_H_MAGIC
    db MOD_VER                  ; MOD_H_VER - 5, so ld_check_hdr (8) and
                                ; drv_check (9) both refuse this file
    db MOD_CTRL                 ; MOD_H_ID
    dw BUILD_NUM                ; MOD_H_BUILD (SPEC.md 2.8.2): refuses a
                                ; CTRL.DRV from another COMMIT...
    dw MOD_STAMP                ; ...and this one refuses a CTRL.DRV from
                                ; another BUILD of this commit - kern_small,
                                ; VIDEO=cga, FONT= - whose kernel puts its
                                ; data somewhere else
    dw modc_end                 ; MOD_H_IMG - vstart is 0, so the end label IS
                                ; the size
    dw CP_NENT                  ; MOD_H_NENT
    dw MODC_SCR                 ; MOD_H_SCR: the whole bss tail, `.modcb`,
                                ; where every byte either row writes lives -
                                ; so a dropped panel AND a dropped settings
                                ; core are KEPT (SPEC.md 2.8.3); 0 on a kernel
                                ; with no cache
%ifdef OS88_SHORTCUTS
    dw modc_e_sc                ; CPE_SC - the core's, so FIRST (SPEC.md 2.8.7)
%endif
    dw modc_e_paint             ; CPE_PAINT
    dw modc_e_onclick           ; CPE_ONCLICK
    dw modc_e_flush             ; CPE_FLUSH
    dw modc_e_tick              ; CPE_TICK
    dw modc_e_onup              ; CPE_ONUP
%ifdef KERN_BIG
    dw modc_e_ondrag            ; CPE_ONDRAG
%endif
    dw modc_e_onkey             ; CPE_ONKEY, including small's typing sample
%ifdef DOCK_OPT
    dw modc_e_dock_geom         ; CPE_DOCK_GEOM: Dock and Display settings
%endif
%ifdef KERN_BIG
    dw modc_e_drvup             ; CPE_DRVUP: OSAPI_DRV_USE's load (117.3)
    dw modc_e_dlg               ; CPE_DLG: OSAPI_DRV_DLG's body (51.10)
    dw modc_e_gate              ; CPE_GATE: the wide face's (SPEC.md 135.4)
%endif
%ifdef VID_EXT
    dw cp_vidsw_e               ; CPE_VIDSW: the wake's way back to the VGA
%endif                          ; (SPEC.md 120.13) - vid_switch's far body -
                                ; or, AL = 0FFh, to Single (120.22)
    dw modc_e_shutdown          ; CPE_SHUTDOWN: confirmation and terminal splash
%ifdef OS88_SHORTCUTS
; -----------------------------------------------------------------------------
; CTRL.DRV IS TWO PARTS ON THE DISK (SPEC.md 2.8.7): the image's first
; MODC_SPLIT bytes PLAIN - the header and the settings core, so a desktop
; gesture's cut-short read is the same request it always was - and then the
; rest as ONE raw LZ4 stream (T word first, os88lz's own; no 'CZ' header),
; which tools/os88mod.py writes and os88drv.image_unwrap reads back. The word
; below is the split, where the host's readers find it (14 + 2 x CP_NENT);
; nothing on the machine reads it. A paragraph, so the panel's expansion has
; an ES:0 of its own, which the decoder wants.
; -----------------------------------------------------------------------------
MODC_SPLIT  equ (MODS_SIZE + 15) & ~15
    dw MODC_SPLIT
;-----------------------------------------------------------------------------
; modc_unz - make CTRL.DRV's two-part file WHOLE (far, from mod_check alone,
;            for the panel's row - never the settings core's; SPEC.md 2.8.7)
; in:  ES = the claim (this image), BP = the bytes that arrived (at least
;      modc_unz_end: mod_need's floor, so these first checks are always
;      here), DS = KERNEL_SEG
; out: BP = MODC_SIZE, the image whole - a whole file left as it came (the
;      ROM's copy, or a plain CTRL.DRV), or a two-part one expanded - or 0 =
;      refused: a file no longer than its plain part, or a stream the decoder
;      refuses. mod_check holds the header's MOD_H_IMG to it.
; clobbers: AX, CX, DX, SI, DI, flags. BX, DS and ES are the caller's (DI is
;      not: mod_check reads the id again only to refuse, and a refusal at
;      BP = 0 arms nothing whatever DI says).
;
; IT RUNS BEFORE mod_check FIXES THE `.cold` WORDS (mod_cfix), so on a kernel
; that slides `.cold` it may far-call nothing there: the decoder is reached
; through its API cell in `.text`. kern_mega's two `.cold` calls are safe,
; its `.cold` never sliding under a module. The file was read to the claim's base,
; so the stream sits right behind the plain part; the decoder's in-place rule
; (SPEC.md 20.13.7) wants it to END where the image ends, U - S above the
; panel's start, so it moves up first - backwards, as the two overlap.
; kern_mega moves it by BYTES: the core is in the settings core's read, and
; on kern_mega a word-sized move is the bytes that would take it over seven
; sectors (3,584), which a gesture would then pay for.
; -----------------------------------------------------------------------------
modc_unz_no:
    xor bp, bp                  ; refused
modc_unz_r:
    retf
modc_unz:
%ifdef KERN_MEGA
    cmp bp, MODC_SIZE           ; U, the image (this assembly's, as the
%else                           ; header's MOD_H_IMG is)
    mov cx, MODC_SIZE
    cmp bp, cx
%endif
    je modc_unz_r               ; whole: the ROM's copy, or a PLAIN file
%ifndef KERN_MEGA
    xchg ax, cx                 ; AX = U
%endif
    mov cx, bp
    sub cx, MODC_SPLIT          ; CX = S, the stream's bytes
    jbe modc_unz_no             ; nothing past the plain part
modc_unz_end:                   ; (mod_need's floor on the file: the checks
    push ds                     ; above are in what arrived)
    push es
    push bx
%ifdef KERN_MEGA
    mov ax, es                  ; kern_mega: ES:0 at the panel by SELECTOR,
    call COLD_SEG:mega_s2segc   ; not by a sum - MEGA_SEL_ODD over the
    add ax, MODC_SPLIT >> 4     ; claim's paragraph plus the split, as
    call COLD_SEG:mega_oddsegc  ; dskw_czexp's .czlo has it. The claim is
    push ax                     ; mem_claim_x's, CONVENTIONAL (mod_hi lifts
                                ; the image above 1MB after the arming, and
                                ; the pool is mx_alloc's), so mega_s2segc has
                                ; a segment for it and never answers 0FFFFh
    push es
    pop ds                      ; DS = the image
    push cx
    lea si, [bp-1]              ; the stream's last byte...
    mov di, MODC_SIZE - 1       ; ...to the image's
    std
    rep movsb
    cld
    lea si, [di+1]              ; DS:SI = U - S, the stream ending at U
    pop cx                      ; CX = S
    pop es                      ; ES:0 = the panel's first byte
%else
    push es
    pop ds                      ; DS = the image
    mov dx, cx
    lea si, [bp-2]              ; the stream's last word...
    mov di, ax
    dec di
    dec di                      ; ...to the image's
    std
    inc cx                      ; an odd S takes one byte more, the core's
    shr cx, 1                   ; last, to U - S - 1: in the panel, under the
    rep movsw                   ; stream, so written before it is ever read
    cld
    mov si, ax
    sub si, dx                  ; DS:SI = U - S, the stream ending at U
    mov cx, dx                  ; CX = S
    mov ax, es
    add ax, MODC_SPLIT >> 4
    mov es, ax                  ; ES:0 = the panel's first byte
%endif
    mov dx, MODC_SIZE - MODC_SPLIT ; the panel's EXACT length
    xor bx, bx
    xor di, di
    mov al, LZ_LZ4              ; (a filtered stream says so itself)
    call KERNEL_SEG:rmk_10e     ; OSAPI_DECOMP (0x01D7, whose label rmk_10e
                                ; is, ending fsx_rkeep's run in front of it):
                                ; DS and ES come back
    mov bp, MODC_SIZE           ; the image, whole
    jnc .out
    xor bp, bp                  ; refused
.out:
    pop bx
    pop es
    pop ds
    retf
%if modc_unz_end - modc_hdr > 127
  %error "mod_check's far call into modc_unz loads its offset as a BYTE, and mod_need's floor on a module file is an imm8"
%endif
%endif
section .modu                   ; ...and the PANEL from here on: the stubs below
                                ; name the UI's bodies, so they are UI too.
                                ; Only the header has to be at offset 0

; --- the far entries, which are the WHOLE reason this is not a body pointer --
; A module's entries are reached by `call far [mod_fp + K]`, so they have to
; END in a `retf`; every body here ends in the near `ret` it has always had.
; So the table names a four-byte stub that near-calls the body and does the
; far return itself - which is `.cold`'s own cpf_*/dwf_* idiom (SPEC.md 2.6)
; moved inside the image, and is why a module author never writes `retf`.
;
; Pointing the table straight at the bodies is what the first build did. It
; does not fault: cp_tick_x's near `ret` popped the far call's OFFSET, left
; CS as the module and the caller's segment on the stack, and execution
; marched forward through whatever the image had after it - which reached the
; panel's own drawing code and painted a Control Panel, with no window, over
; the desktop, once a minute. Nothing errored and nothing hung.
%include "shutdown.inc"

modc_e_flush:                           ; a stub still, because shutdown calls
%ifdef KERN_BIG                         ; the body NEAR as well. The wide face
            call cp_wclose              ; goes with the panel (SPEC.md 135.2) -
            mov byte [cp_tickp], CP_ITIME ; (and no driver page ticks, 31.9.4)
%endif                                 ; FIRST, so a Test... running reverts
            call cp_flush_close_x       ; before SYSTEM.CFG is written (135.9.3)
            retf
;
; THE OTHER FIVE ARE THE BODIES, entered far and leaving by kretf_bp - the
; KENT frame's own ladder with the `retf` this needs (SPEC.md 2.6.1: the body
; owns the far return and the thunk in the middle is deleted). Each of them
; has exactly one caller, its header slot, and opens with kentm_bp, so the
; whole difference from the stub was the four bytes of `call` + `retf`
; (CTRL.DRV size pass 1). A near `ret` in one of them is the failure above.

kretf_bp:         pop bp
                  pop di
                  pop si
                  pop dx
                  pop cx
                  pop bx
                  pop ax
                  retf
%ifdef KERN_BIG

; -----------------------------------------------------------------------------
; modc_e_drvup - CPE_DRVUP: OSAPI_DRV_USE's UP (SPEC.md 117.3), entered FAR
; in:  AL = a DRVC_* class
; out: CF = 0 that class's first drv_tab row is loaded (or was); CF = 1 and
;      AX = the DRVE_* its row banked (DRVE_NOENT: no row of that class)
; clobbers: AX
;
; cp_drv_click's .try with the bookkeeping taken out: the same row walk the
; page's bands index, the same cdl_load - and NOT the want, the answer or
; cp_wdset, because nobody answered this page (osapi_drv_use_x's header).
; -----------------------------------------------------------------------------
modc_e_drvup:
%ifdef OS88_WALL
    cmp al, DRVC_WALL           ; THE WALLPAPER DOOR (SPEC.md 136.12.4): not a
    jne .cls                    ; class - no row answers it - but CPG_WALL's
    call cp_unpromise           ; (an open panel is COVERED by the caller's
                                ; window, and its page is about to change
                                ; under it: no raise cache, SPEC.md 31.12)
    mov al, WLG_MEM             ; MEM, ES:SI = the caller's .WAL, CX bytes
    call cp_wall_gate           ; CF, AL = WLR_*
    mov ah, 0                   ; AX = the reason (`mov` keeps CF)
    retf
.cls:
%endif
    push bx
    push dx
    mov dl, al                  ; DL = the class, DH = the row
    xor dh, dh
.row:
    mov al, dh
    call cp_drvrow              ; BX = the row
    cmp word [bx+DRVR_FILE], 0
    je .next                    ; an empty table row
    cmp [bx+DRVR_CLASS], dl
    je .found
.next:
    inc dh
    cmp dh, DRV_MAX
    jb .row
    mov ax, DRVE_NOENT
    stc
    jmp short .out
.found:
    xor ax, ax                  ; CF = 0
    cmp [bx+DRVR_SEG], ax
    jne .out                    ; up already: the tick's own first test
    call cdl_load               ; CF = 1 and [row+DRVR_ERR] on a refusal
    mov al, [bx+DRVR_ERR]       ; (neither MOV touches CF)
    mov ah, 0
.out:
    pop dx
    pop bx
    retf

; -----------------------------------------------------------------------------
; modc_e_dlg - CPE_DLG: OSAPI_DRV_DLG's body (SPEC.md 51.10), entered FAR
; in/out: driver.inc's osapi_drv_dlg_x header - the cell's whole contract
;
; **IT LIVES HERE BECAUSE IT CAN ONLY SUCCEED WHILE A PANEL IS OPEN**: it
; borrows the Control Panel's window, so its own `cp_live` test refuses on
; any machine with no panel up - and a panel up is this image loaded. The
; resident cell is `jmp far [CPFP + CPE_DLG*4]`, so with no image the slot is
; mod_gone's CF = 1, registers kept, which is the answer the body gave there
; (and it writes nothing at all on that path, where the body staged the mode,
; proc, segment and name before cp_live refused - nothing reads them unarmed).
; With the image loaded and no panel up, cp_live refuses exactly as before.
; Nothing new asks for the system disk: the slot never loads the image. Its
; completion, drv_dlg_done_x, stays resident - a kernel window's callback.
; (kernel size pass 14: 106 bytes of `.cold`.)
; -----------------------------------------------------------------------------
modc_e_dlg:
    call kentm_bp               ; KENT: push ax..bp (kretf_bp below)
    cmp word [fdlg_win], 0      ; ...ALREADY UP, the header's third refusal,
    jne .no                     ; asked before anything is written
    mov ah, al                  ; the MODE rides in AH across the fences: AL is
    mov bx, es                  ; what drv_row_ix_of answers in
    CPXC drv_pub_seg            ; a published driver's, and nobody else's
    jc .no
    CPXC drv_row_ix_of
    jc .no
    call cp_drvrow              ; BX = the row this segment is running
    mov [drv_dlg_mode], ah      ; NOTHING IS WRITTEN UNTIL BOTH FENCES PASS
    mov [drv_dlg_cb], di        ; (SPEC.md 51.10)
    mov ax, [bx+DRVR_SEG]
    mov [drv_dlg_seg], ax
    mov di, drv_dlg_name        ; the default name is the CALLER'S data, staged
    mov byte [di], 0            ; the way every N cell stages a file name -
    or si, si                   ; fdlg_setname reads through DS
    jz .named
    mov cx, 12
    CPXC fm_ncpye               ; ES:SI (the driver's) -> DS:DI (ours), NUL
.named:
    mov [drv_dlg_row], bx       ; ARMED LAST: until this store there is nothing
                                ; for a commit to dispatch into
    CPXC cp_live                ; the panel: our page is inside its window
    jc .disarm
    mov bx, [di+I_WIN]
    or bx, bx
    jz .disarm
    mov si, drv_dlg_name
    cmp byte [si], 0
    jne .go
    xor si, si                  ; no default: SPEC.md 38.10's remembered name,
.go:                            ; not a kernel address holding an empty string
    mov di, drv_dlg_done_x      ; the COLD body: a kernel window's callback
                                ; is dispatched into `.cold` (SPEC.md 2.6.3)
    mov al, [drv_dlg_mode]
    CPXC fdlg_open_x
    jc .disarm                  ; ...and not taken is CF = 0, the answer
.out:
    jmp kretf_bp
.disarm:
    mov word [drv_dlg_row], 0
.no:
    stc
    jmp short .out

; =============================================================================
; THE WIDE FACE (SPEC.md 135): CPWIDE.DRV beside this image
;
; This image keeps every setting, every state change and every compact page;
; CPWIDE.DRV draws the wide chrome and hosts these pages in its page area.
; [cp_wide] says which face is up, and only cpg_open (at the open) and
; cp_wclose (at the close) write it.
; =============================================================================

; -----------------------------------------------------------------------------
; cp_wfwd - CPWF's body: the far entry's forward to the wide face
; in:  the entry's registers; [sp] = the address of CPWF's code byte
; out: compact: back to the entry's own body, past the code byte, every
;      register as it came. Wide: CPWIDE.DRV's cpw_ev with BP = the code, and
;      this returns FAR for the entry - CPWIDE.DRV preserves every register,
;      BP is put back here
; -----------------------------------------------------------------------------
cp_wfwd:
    push bp
    mov bp, sp                  ; [bp+2] = the address of the code byte
    cmp byte [cs:cp_wide], 0
    jne .wide
    inc word [bp+2]             ; past the code byte: the compact body
    pop bp
    ret
.wide:
    mov bp, [bp+2]              ; BP -> the code byte...
    mov bp, [cs:bp]             ; ...and the byte after it
    and bp, 0x00FF              ; BP = the event (CWV_*). No register is
    call far [CPWFP]            ; borrowed for it (driver size pass 2: -6,
    pop bp                      ; the compact path the same instructions)
    inc sp                      ; the near frame CPWF pushed (inc keeps CF)
    inc sp
    retf

; -----------------------------------------------------------------------------
; cp_wclose - the wide face goes, if it is up: CWV_CLOSE (its asset claim
; freed and the compact template put back), then MOD_CPW dropped. Called at
; the panel's close (modc_e_flush) and by cpg_open before it chooses again.
; in:  nothing. out: nothing; every register kept
; -----------------------------------------------------------------------------
cp_wclose:
    cmp byte [cs:cp_wide], 0
    je .r
    push ax
    push bp
    mov bp, CWV_CLOSE
    call far [CPWFP]
    mov al, MOD_CPW
    CPXC mod_drop
    CSDO mov byte [CSEG cp_wide], 0
    pop bp
    pop ax
.r:
    ret

; cp_wlist - cp_list on the wide face: CPWIDE.DRV redraws its own page list
; (and its status line's driver count). Every register kept
cp_wlist:
    push bp
    mov bp, CWV_LIST
    call far [CPWFP]
    pop bp
    ret

; -----------------------------------------------------------------------------
; modc_e_gate - CPE_GATE (SPEC.md 135.4), entered FAR: every call CPWIDE.DRV
;               makes into this image, and the open's face choice
; in:  AH = a CPG_* opcode (cpwlay.inc); the op's own registers
; out: the op's; CF = 1 for an opcode past CPG_N
;
; The first CPG_NFAR ops ARE the compact face's far entries, entered past
; their forward (CPWF) with the edge's registers: a hosted page's press,
; release, drag, tick and key run the compact bodies unchanged, and those end
; in their own `retf`. Every other op is a near proc here, returning through
; this entry's `retf`. Dispatch is a `ret` into the table's word, so no
; register carries the target.
; -----------------------------------------------------------------------------
modc_e_gate:
    cmp ah, CPG_N
    cmc                         ; CF = 1: past CPG_N, refused...
    jc .r                       ; ...through the near ops' own `retf`
    cmp ah, CPG_NFAR
    jb cpg_jmp                  ; a far body: it owns the far return
    call cpg_jmp                ; a near op: it returns here
.r:
    retf
cpg_jmp:
    ; STKBALANCE-OK: the `ret` below IS the dispatch - it pops the target this writes into the slot it pushed
    push bx                     ; [sp+2] = the slot the target goes in
    push bp
    mov bp, sp
    mov bl, ah
    xor bh, bh
    shl bx, 1
    mov bx, [cs:bx + cpg_tab]
    xchg bx, [bp+2]             ; the slot = the target, BX = the caller's
    pop bp
    ret

cpg_tab:
    dw cp_onclick_x             ; CPG_HCLICK   CX/DX screen, SI = the window
    dw cp_onup_x                ; CPG_HUP      ...the same
    dw cp_ondrag_x              ; CPG_HDRAG    ...the same
    dw cp_tick_x                ; CPG_HTICK    nothing
    dw cpg_hkey                 ; CPG_HKEY     BX = the key, SI = the window
    dw cpg_open                 ; CPG_OPEN     nothing (cp_open_x's)
    dw cpg_hpaint               ; CPG_HPAINT   BX = the window
    dw cp_item_name             ; CPG_NAME     AL = a record -> SI
    dw cpg_drvon                ; CPG_DRVON    AL = a drv_tab row
    dw cpg_drvoff               ; CPG_DRVOFF   AL = a row
    dw cpg_drvwant              ; CPG_DRVWANT  AL = a row, CL = 0/1
    dw cpg_drvttl               ; CPG_DRVTTL   AL = a row -> SI
    dw cpg_drvstat              ; CPG_DRVSTAT  AL = a row -> SI
    dw cpg_drvmem               ; CPG_DRVMEM   AL = a row -> AX
    dw cp_vid_set               ; CPG_VIDSET   AL = a VID_*, CL = a class
    dw cpg_vxcall               ; CPG_VXCALL   AL = a VXV_*, CL = a class
    dw cp_vgc_tog               ; CPG_VGC      nothing
    dw cp_thm_apply             ; CPG_THMSET   AL = a THM_*
    dw cp_thm_cust              ; CPG_THMCUST  nothing
    dw cp_thm_saver             ; CPG_SAVER    nothing
    dw cp_wdset                 ; CPG_WDSET    nothing
    dw cp_repost                ; CPG_REPOST   nothing
    dw cpg_line                 ; CPG_LINE     -> AX:SI the page's line, CF = 1 none
%ifdef GFX_VGA
    dw cpg_ink                  ; CPG_INK      AL = 0/1 -> SI (SPEC.md 39.35.2)
%else
    dw cpg_none
%endif
%ifdef KERN_BIG
    dw cp_vid_fcok              ; CPG_FCOK     -> CF = 1 greyed (SPEC.md 120.15)
%else
    dw cpg_none
%endif
    dw cpg_vidarr               ; CPG_VIDARR   AL = 0/1/2 (SPEC.md 135.9.5)
    dw cpg_glyph                ; CPG_GLYPH    CX/DX screen, AL, BL = greyed
    dw cpg_none, cpg_none       ; 27-28: reserved for S8, unused - refused
    dw cp_thm_pre               ; CPG_THMPRE   nothing
    dw cp_wall_gate             ; CPG_WALL     AL = 0/1/2, SI (SPEC.md 136.4.1)
%ifdef OS88_DRIVERS
    dw cp_bk_gate               ; CPG_BAK      AL = 0/1/2 (SPEC.md 31.17.5)
%else
    dw cpg_none
%endif
%if ($ - cpg_tab) / 2 != CPG_N
  %error "ctrl: cpg_tab and the CPG_* opcodes (cpwlay.inc) disagree"
%endif

;cpg_none: an opcode this build has no body for - CF = 1, which is
; cp_ctl's own `stc / ret` (driver size pass 2: -2)
cpg_none    equ cp_ctl.no

; -----------------------------------------------------------------------------
; cp_wall_gate - CPG_WALL (SPEC.md 136.4.1): the wallpaper, for both faces
; in:  AL = 0 query, 1 choose (SI = a NUL path in the kernel segment), 2 none,
;      3 HERE (SI = a bare name in the current folder), 4 MEM (ES:SI, CX =
;      a .WAL in memory), 5 BROWSE (SPEC.md 136.12.2)
; out: CF = 0, AL = 0/1 (query: SI = the name, staged); CF = 1, AL = WLR_*
;
; The gate owns what WALL.DRV cannot: the module's need/drop bracket - held
; exactly while a wallpaper is shown, so a refused CHOOSE with none shown
; drops it again - and the 'WP' byte, owed at the close (SPEC.md 31.8).
; QUERY loads nothing: unloaded, the slot is mod_gone (CF = 1) and AL is
; still the 0 it came in as.
; -----------------------------------------------------------------------------
cp_wall_gate:
    cmp al, WLG_BROWSE
    ja .op
    je .browse
    cmp al, WLV_NONE
    je .none
    or al, al                   ; (CF = 0: a verb)
    jz .verb                    ; QUERY: the module's answer, or mod_gone's
    cmp al, WLG_HERE
    jb .need                    ; CHOOSE: the gate's number is the verb's
    inc ax                      ; HERE 3, MEM 4 -> WLV_HERE 4, WLV_MEM 5
.need:
    push ax
    mov al, MOD_WALL
    CPXC mod_need               ; CHOOSE: the module first
    pop ax
    jc .nomod
    clc
    call far [WLFP]             ; CF = 0: a verb, AL = WLV_CHOOSE/HERE/MEM
    jc .fail
    mov byte [drv_cfg+CFG_WP], 1
    jmp cp_repost               ; ...remembered on close and every window
                                ; repainted (CF = 0 kept: `mov`, `inc`)
.fail:
    or ah, ah                   ; AH = 0: nothing is shown (a fresh load, or
    jnz .keep                   ; none before) - so the module goes again
    push ax
    mov al, MOD_WALL
    CPXC mod_drop
    pop ax
.keep:
    stc
    ret
.none:
    mov byte [drv_cfg+CFG_WP], 0
    call cp_wdset               ; None is a choice: remembered, shown or not
    clc
    call far [WLFP]             ; AL = WLV_NONE: unhooked (mod_gone: CF = 1,
    jc .zero                    ; nothing was loaded)
    push ax
    mov al, MOD_WALL
    CPXC mod_drop
    pop ax
    call cp_repost
.zero:
    xor al, al
    ret
.nomod:
    mov al, WLR_MOD
    ret
.op:
    mov al, WLR_OP
    stc
    ret
.verb:
    call far [WLFP]
    clc
    ret
; BROWSE (SPEC.md 136.12.1): the Standard File dialog over the panel, its
; completion the panel's own drag edge - cpf_cp_ondrag, resident already -
; which modc_e_ondrag's head turns into cp_brw_done while the dialog's own
; [fdlg_rqcb] names it (no flag of ours: kern_mega's CTRL.DRV had no room)
.browse:
    push bx
    push si
    push di
    xor si, si                  ; no default: SPEC.md 38.10's remembered name
    xor ax, ax                  ; AL = 0: Open
    call cp_fdlg                ; ...[fdlg_rqcb] = cpf_cp_ondrag: ARMED
    jc .bno
    xor ax, ax                  ; CF = 0, AL = 0
    jmp short .bout
.bno:
    mov al, WLR_OP
    stc
.bout:
    pop di
    pop si
    pop bx
    ret

; cp_fdlg - the Standard File dialog over the panel, its answer to the
; panel's own drag edge (cpf_cp_ondrag, a COLD offset: a kernel window's
; callback; modc_e_ondrag's head routes it - SPEC.md 136.12.1, 31.17)
; in:  AL = 0 Open / 1 Save, SI = a default name (staged) or 0
; out: CF = 0 the chooser is up; CF = 1 no live panel, or refused (one up
;      already). AX kept; BX, DI spent. Browse... and both Backup buttons
cp_fdlg:
    push ax
    CPXC cp_live                ; DI = the panel's record (AL spent)
    pop ax
    jc .r
    mov bx, [di+I_WIN]
    mov di, cpf_cp_ondrag
    CPXC fdlg_open_x
.r:
    ret

cpg_hkey:
    mov ax, bx                  ; W_ONKEY's AX: AH carried the opcode
    jmp cp_onkey_x

; cpg_vidarr - CPG_VIDARR: the desktop line's body (cp_vid_arr) for the wide
; Display page, every register kept and CF its answer (SPEC.md 135.9.5)
cpg_vidarr:
    call kentm_si
    call cp_vid_arr
    jmp kretm_si
; cpg_glyph - CPG_GLYPH: os88ui_glyph, the greyed flag in BL because AH is
; the opcode (SPEC.md 135.9.5). Keeps every register
cpg_glyph:
    push ax
    mov ah, bl
    CPXN os88ui_glyph           ; IN THIS IMAGE (OS88UI_KGLYPH, fdlg.inc)
    pop ax
    ret

; -----------------------------------------------------------------------------
; cpg_open - CPG_OPEN: choose the face, and open the panel (cp_open_x)
; in:  nothing. out: CF = 0 the panel is up (or was, and is fronted); CF = 1
;      app_launch refused - no instance slot, no window - and the beep has
;      sounded (SPEC.md 34.3). Every register kept. A refusal of the FACE at
;      any step is the compact face, silently, with whatever was taken given
;      back
;
; A panel already up keeps its face: app_launch only fronts it. Otherwise
; this is the work KD_INIT did (the press state and the arm cleared - nothing
; between here and the window being shown can arm anything), then SPEC.md
; 135.2's predicate - a VGA or VESA primary whose WORK AREA (the band wm_fit
; places windows in) holds the 616x408 face - then
; MOD_CPW, then CPWIDE.DRV's own open: the window's size written into cp_tpl
; (its icons and catalog are its own image's bytes, so once mod_need has the
; image the open cannot refuse - SPEC.md 135.2).
; -----------------------------------------------------------------------------
cpg_open:
    push ax
    push di
    CPXC cp_live
    jnc .out                    ; up already: its face stays
%ifdef VID_EXT
    call cp_vx_mig              ; a VE byte the driver fell back from (120.28.3)
%endif
    call cp_wclose              ; a face an open never showed (app_launch
    xor ax, ax                  ; refused it)
    mov [cp_down], al
    call COLD_SEG:os88ui_arm_f
%ifdef VID_EXT                  ; VID_VGA, VID_VESA or VID_MCGA (SPEC.md
  %if VID_VGA != 0 || VID_VESA != 4 || VID_MCGA != 5 ; 135.2 step 4): the kinds
    %error "cpg_open: VGA, VESA and MCGA must be the kinds 0, 4 and 5"
  %endif
    mov al, [vid_kind]          ; 0, 4 and 5 pass; Hercules, CGA and EGA
    dec ax                      ; (1, 2, 3) are 0..2 here: one test. (AX: AH
                                ; borrows only for VGA's 0, which goes on to
                                ; reload AX - the refusals keep AH = 0, vsp1)
    cmp al, 3
    jb .out
%else
    cmp byte [vid_kind], VID_VGA
    jnz .out
%endif
    mov ax, [vid_band_xe]       ; THE WORK AREA, not the screen (SPEC.md 135.2
    sub ax, [vid_band_x0]       ; step 4): the band wm_fit clamps every window
    cmp ax, CPW_W1 + CPW_FITX   ; to, less a side Dock's columns - so a Dock on
    jb .out                     ; the left or right of a 640 screen is the
    mov ax, [vid_dock_y0]       ; compact face, and the Dock page stays in
    sub ax, MBAR_H + 1          ; reach to move it back. ...and its rows, as
    cmp ax, CPW_H1              ; wm_fit's height clamp counts them (one
    jb .out                     ; short of the dock's top)
    cmp byte [mod_f_cpw], 0     ; refused before: no lookup (SPEC.md 135.2).
    je .out                     ; The name is RESIDENT, so this outlives a
    mov al, MOD_CPW             ; re-adopted image's bss, which a re-adoption
    CPXC mod_need               ; zeroes (2.8.3) - and a VGA booted off the
    jnc .have                   ; 360KB disk stays at no int 13h a press
    mov byte [mod_f_cpw], 0     ; no CPWIDE.DRV: compact, and no later open
    jmp .out                    ; searches the disk for it again
.have:
    push bp
    mov bp, CWV_OPEN
    call far [CPWFP]            ; the size into cp_tpl; it answers CF = 0
    pop bp                      ; always (CPWIDE.DAT is the image's own bytes
    CSDO mov byte [CSEG cp_wide], 1 ; since driver size pass 2: no read, no
                                ; claim, so no refusal past mod_need's)
.out:
    mov al, KIND_CTRL           ; ...and the launch, cp_open_x's own lines
    KDOOR app_launch            ; until the face moved here: CF = 1 is the
    jnc .up                     ; panel refused (no instance slot, no window)
    call cp_wclose              ; - not about the disk, so the beep it always
    KDOOR snd_beep              ; was - and a face it chose goes with it
    stc
.up:
    pop di
    pop ax
    ret

; cpg_hpaint - CPG_HPAINT: the selected page at the hosted origin, its own
; erase and all (cp_page). BX = the window; every register kept
cpg_hpaint:
    call kentm_bp
    call cp_origin
    call cp_page
    call cp_dwide               ; CF = 1: a wide page, which laid its own
    jmp kretm_bp                ; ground - the wide face lays none (135.3.1)

; --- the Drivers page's ops (SPEC.md 135.4, 135.8): AL = a drv_tab row ------
cpg_drvon:                      ; load it, if it is down
    push bx
    call cp_drvrow
    cmp word [bx+DRVR_FILE], 0
    je .r
    cmp word [bx+DRVR_SEG], 0
    jne .r
    call cp_drv_on
.r:
    pop bx
    ret
cpg_drvoff:                     ; unload it (VESA.DRV: the VGA first), and
    push bx                     ; not wanted
    call cp_drvrow
    cmp word [bx+DRVR_FILE], 0
    je .r
    call cp_drv_off
.r:
    pop bx
    ret
cpg_drvwant:                    ; CL = the want bit alone, answered and owed
    push bx
    call cp_drvrow
    mov [bx+DRVR_WANT], cl
    call cp_drv_ans
    pop bx
    ret
cpg_drvttl:                     ; SI = its title, staged ('' for no row)
    push bx
    call cp_drvrow
    mov si, cp_sbuf
    mov byte [si], 0
    cmp word [bx+DRVR_FILE], 0
    je .r
    mov si, [bx+DRVR_TITLE]
    add si, drvt_base           ; (DRV_TITLES, this image's: `cs:`)
    call cp_stage
.r:
    pop bx
    ret
cpg_drvstat:                    ; SI = what it is doing now, staged
    push bx
    call cp_drvrow
    call drv_status_x
    pop bx
    ret
cpg_drvmem:                     ; AX = its drv_memk word (DRVM_PLUS in bit 15)
    push bx
    cbw                         ; (a row is under DRV_MAX: AH = 0)
    xchg ax, bx
    shl bx, 1
    mov ax, [cs:drv_memk + bx]
    pop bx
    ret
cpg_vxcall:                     ; a verb to VESA.DRV (cp_vid_vxcall)
%ifdef VID_EXT
    jmp cp_vid_vxcall
%else
    stc                         ; kern_mega: no VESA.DRV to ask
    ret
%endif

%endif

; -----------------------------------------------------------------------------
; modc_e_onkey - CPE_ONKEY: driver fields and the Keyboard sample (31.16)
; in:  AL = ASCII, AH = scan code, SI = the window; the gfx lock is HELD
; out: nothing; every register preserved
;
; **THE PANEL HAD NO KEYBOARD AT ALL** until this: `cp_tpl`'s onkey word was 0,
; which is why the hard disk's geometry is typed with `-` and `+`. Everything
; on the five static pages is a radio, a check box or a button and has nothing
; to do with a key, so what this exists for is a DRIVER's page with a typed
; field in it - the RAM disk's size is the first - and it forwards to exactly
; that, or drops the key.
;
; **IT IS IN THE IMAGE, and it was resident for a reason that has gone.** When
; it was written a fifth entry meant a fifth far-pointer slot for EVERY module,
; in `.bss` every machine carries, and forty resident bytes was the cheaper of
; the two. SPEC.md 2.8.1's per-module slot blocks retired that cap: an entry
; now costs this module's own four bytes, so the body came in beside
; cp_item_click and what stays resident is cpf_cp_onkey's five - a far call and
; a `ret`. It asks cp_drv_item the record-space question rather than carrying
; its own copy of it, which only a body OUTSIDE the image had to.
;
; An unclaimed key is DROPPED and not beeped at: a Control Panel is not a text
; window, and every key that reaches it while a button page is showing would
; otherwise be an error the user did not make.
; -----------------------------------------------------------------------------
modc_e_onkey:
%ifdef KERN_BIG
    CPWF CWV_KEY                ; the wide face's, while it is up (135.4)
%endif
cp_onkey_x:                     ; (CPG_HKEY enters here, past the forward)
    call kentm_bp                ; KENT: push ax..bp
%ifdef KERN_BIG                 ; the origin FIRST: a driver's key carries the
    push ax                     ; pane's DI/DX as well (SPEC.md 31.9.4)
    mov bx, si
    call cp_origin
    add di, CP_RX
    pop ax
    cmp byte [cp_sel], CP_IKEY
    jne .driver
%else
    cmp byte [cp_sel], CP_IKEY
    jne .driver
    push ax                     ; cp_origin spends AX: preserve the typed word
    mov bx, si
    call cp_origin
    add di, CP_RX
    pop ax
%endif
    call cp_key_key
%ifdef KERN_BIG                 ; (kern_small: .driver IS .out - pass 21, -2)
    jmp short .out
%endif
.driver:
%ifdef KERN_BIG
    xchg dx, ax                 ; DX = the KEY: cp_drv_ev hands DX to the page
    mov ax, DSV_CPKEY           ; in BX, which is where 31.9.2 wants it - and
    call cp_drv_ev              ; NOT in AX, which is the dispatcher's CLASS.
                                ; A static page, a page that went away or one
                                ; that takes no keys: the key is dropped
%endif
.out:
    jmp kretf_bp

%ifdef DOCK_OPT
modc_e_dock_geom: call cpd_geom
    retf
DOCK_GEOM cpd, KSWK

%endif
section .cold                   ; ...and the two that stay resident

; CP_LIVE - CF = 0 a Control Panel is open, DI = its record; spends AL. The
; question is driver.inc's cp_live on the build that has one (kernel size
; pass 14), and the seven bytes it is everywhere else
%macro CP_LIVE 0
%ifdef OS88_DRIVERS
    call cp_live
%else
    mov al, KIND_CTRL
    KDOOR inst_find_kind
%endif
%endmacro

; -----------------------------------------------------------------------------
; cp_tick_due_x - is a live Date/Time page showing?
;
; RESIDENT (SPEC.md 2.8): ui_task calls this once a second whether or not a
; Control Panel exists, so in the module it would read CTRL.DRV off the floppy
; every second forever. It is also its own gate - the whole body is the test -
; so there is nothing here that wanted to be in the image.
;
; FAR, and cpf_cp_tick_due IS it: that slot's once-a-second call lands in the
; body, where it went through a `call / retf` thunk, and cpf_cp_tick - the one
; near caller, once a minute - pushes CS for the `retf` (kernel size pass 20:
; -3, and a near call and its `ret` off every second's tick)
; -----------------------------------------------------------------------------
cpf_cp_tick_due:
cp_tick_due_x:
    push ax
    push bx
    push di
    mov al, [cp_sel]
%ifdef KERN_BIG
    xor al, [cp_tickp]          ; Date/Time, or Display in a test (135.9.4)
%else
    xor al, CP_ITIME            ; ...and `xor` leaves CF = 0, so every "no"
%endif
    jnz .out                    ; below can go straight to .out
    CP_LIVE                     ; CF = 1: no live Control Panel
    cmc
    jnc .out
    mov bx, [di+I_WIN]
    test byte [bx+W_FLAGS], 2   ; visible? (`test` clears CF too)
    jz .out
    stc
.out:
    pop di
    pop bx
    pop ax
    retf

; -----------------------------------------------------------------------------
; cp_drv_gone_x - a driver's page is on screen no longer (SPEC.md 31.9)
;
; in:  nothing
; out: nothing; [cp_sel] is clamped off a page that has gone
; clobbers: flags
;
; RESIDENT, for a sharper reason than cp_tick_due_x's. drv_release calls this
; whenever a PUBLISHED driver detaches, and one of those callers is
; drv_shutdown on the way to a warm boot - which ui_cmd_reboot reaches AFTER
; cp_flush_close has already dropped this module. In the image it would read
; CTRL.DRV back off the floppy, during shutdown, to fix one byte nothing will
; read again.
;
; It carries its own copy of cp_drv_item's test rather than far-calling the
; module for it. Five instructions, and the alternative is a boundary crossing
; in the one direction this design does not otherwise have (kernel -> module
; is a thunk; module -> kernel is a cw_* shim; resident -> module for a
; five-instruction predicate is neither).
; -----------------------------------------------------------------------------
%ifdef OS88_DRIVERS             ; (its one caller, drv_release, is)
cp_drv_gone_x:
    push ax
    mov al, [cp_sel]
    cmp al, CP_ITEMS            ; RECORD space (SPEC.md 31.10.1): [cp_sel] names
    jb .out                     ; a record, so the boundary is the table's
    sub al, CP_ITEMS            ; LENGTH and not [cp_nst], the count on screen -
                                ; a static row cannot have gone anywhere
    call drv_cp_class_x         ; CF=1: that class publishes no page now
    jnc .out
    mov byte [cp_sel], 0        ; Scheduler: the boot selection, always there
.out:
    pop ax
    ret
%endif

section .modu                   ; ...and back to the panel's image

; -----------------------------------------------------------------------------
; cp_paint_x - W_PAINT for the Control Panel window (far body of cp_paint_x)
;
; in:  SI = window ptr (content already white-filled, gfx lock held)
; out: nothing
; clobbers: nothing (flags only; leaves [gfx_color] whatever the page left)
; The item list, the divider between the panes, then the selected item's
; page. DI/BP hold the content origin - the panel's own coordinate system,
; derived from the live window rect, never a screen constant - and every
; helper below takes it in the same pair.
; -----------------------------------------------------------------------------
modc_e_paint:                   ; CPE_PAINT, entered FAR (see kretf_bp)
%ifdef KERN_BIG
    CPWF CWV_PAINT              ; the wide face paints its own (SPEC.md 135.3)
%endif
cp_paint_x:
    call kentm_bp                ; KENT: push ax..bp

    mov bx, si                  ; wm_content takes the window in BX
    call cp_origin              ; DI = content left, BP = content top

    call cp_list                ; left pane
    call cp_divider             ; the rule between them
    call cp_page                ; right pane: the selected item's page

    jmp kretf_bp

; -----------------------------------------------------------------------------
; cp_onclick_x - W_ONCLICK for the Control Panel window (far body)
;
; in:  CX = x, DX = y (ABSOLUTE screen coords), SI = window ptr
;      (gfx lock held by the caller, call already billed to the instance)
; out: nothing
; clobbers: nothing (flags only; [gfx_color] left wherever the redraw ended)
; Comparisons are SIGNED throughout - wm_hit dispatches the window's 1px
; border as content, so a content-relative coordinate can legitimately be
; negative or one past the content. A click left of the divider picks a list
; item: on a different one it becomes the selection and both panes are
; redrawn in place, on the live one (or in the empty space below the rows)
; nothing happens. A click right of the divider is handed to the selected
; item's page click proc in pane-relative coordinates; the divider column
; itself belongs to the page side and lands in its left gutter, which every
; page ignores. The lock is already held, so no gfx_lock/gfx_unlock and no
; wm_paint_all here (that would deadlock or recurse) - a page that needs
; other windows repainted posts a deferred flag instead (SPEC.md 31.2).
; -----------------------------------------------------------------------------
modc_e_onclick:                 ; CPE_ONCLICK, entered FAR (see kretf_bp)
%ifdef KERN_BIG
    and word [fdlg_rqcb], 0     ; a press ends a Browse wait a CANCEL left
                                ; armed, on either face: no chooser is up, or
                                ; fdlg_grab would have swallowed it (136.12.1)
    CPWF CWV_CLICK              ; ...and every edge after it: CPWIDE.DRV
%endif                          ; hands a hosted page's back (CPG_HCLICK..)
cp_onclick_x:
    call kentm_bp                ; KENT: push ax..bp

    call cp_crel                ; DI/BP = the origin, CX/DX content-relative

    cmp cx, CP_DIVX
    jge .page

%ifdef DOCK_OPT
    call cp_lscroll             ; --- left pane: the list's arrows? (31.1.5)
    jc .done
%endif
    call cp_pick                ; ...which row? ---
    jc .done                    ; below the last row: nothing
    mov ah, al                  ; AH = the ORDINAL, banked: cp_v2r clobbers AL
    call cp_v2r                 ; ...and which RECORD that row names
    cmp al, [cp_sel]
    je .done                    ; already showing: change nothing

    ; --- THE BAR MOVES AND THE PANE DOES NOT (SPEC.md 31.1.4) --------------
    ; cp_list used to be the redraw path here, and it erases the whole left
    ; pane: moving one highlight blanked every row on it and re-lettered them
    ; all, on every click, which is SPEC.md 13.14.6 rule 1 exactly. Two rows
    ; change, so two rows are drawn - and cp_listrow draws an unselected bar
    ; in the GROUND, so the row that loses the highlight clears it by drawing
    ; its replacement rather than by being blanked.
    ;
    ; [cp_sel] MOVES FIRST and both rows are drawn after it, because
    ; cp_listrow reads [cp_sel] itself to decide which way round a row goes.
    ; cp_r2v does not read it, so the old record's ordinal comes out the same
    ; either side of the move.
    push ax                     ; AL = the new record, AH = the new ordinal
%ifdef DOCK_OPT
    mov [cp_lsel], al           ; ...chosen ON the list, so already in view
%endif
%ifdef OS88_DRIVERS
    mov byte [cp_dview], 0      ; another page: the Drivers page comes back
%endif                          ; as its list (SPEC.md 31.15)
    xchg al, [cp_sel]           ; AL = the record the bar is LEAVING
    call cp_r2v                 ; ...and its ordinal - CF = 1 hidden and so on
    jc .newbar                  ; no row: cannot happen while [cp_sel] is what
    call cp_listrow             ; is SHOWN. The row that loses the bar...
.newbar:
    pop ax
    mov al, ah
    call cp_listrow             ; ...and the one that gains it
    call cp_page                ; ...and swap the page under it
    jmp .done

.page:                          ; --- right pane: hand it to the page ---
    sub cx, CP_RX               ; CX = pane-relative x (negative in the
                                ; gutter between divider and pane)
    add di, CP_RX               ; DI = pane left; pane top = content top
%ifdef KERN_BIG
    mov al, [cp_sel]            ; SPEC.md 13.8.4: a DRIVER page is handed the
    call cp_drv_item            ; press verbatim and owns the whole gesture -
    jnc .drvpress               ; [cp_probe] is a KERNEL byte and a driver's
                                ; ladder has never heard of it, so a driver
                                ; told to identify would ACT
    mov al, 2                   ; SPEC.md 13.8.3: run the ladder to IDENTIFY,
    call cp_pgprobe             ; acting on nothing but a row that SELECTS -
    or al, al                   ; mode 2, and only this caller passes it
    jz .done
    xor ah, ah
    call COLD_SEG:os88ui_arm_f
    call cp_setdown             ; ...and the pressed look
    jmp short .done
.drvpress:
    call cp_item_click          ; its own arm, its own down state, its own
%else                           ; release (DSV_CPUP)
    call cp_item_click          ; kern_small acts on the press, which is what
%endif                          ; it did before and all it can afford
.done:
    call cp_key_apply           ; page/popup returned: now optional file I/O
    jmp kretf_bp

; -----------------------------------------------------------------------------
; cp_onup_x - W_ONMOUSEUP (SPEC.md 13.7/13.8.3): a panel control fires HERE
; in:  CX = x, DX = y (SCREEN, possibly outside the window), SI = window ptr;
;      gfx lock held
; out: nothing
;
; The release re-runs the same ladder the press ran and acts only if it lands
; on the same control - so a mis-aimed press is cancelled by sliding off, which
; is what SPEC.md 13.6 says a control with no safe prefix action wants.
;
; A point OUTSIDE the pane resolves to 0 and cancels for free: cp_pgprobe
; hands the ladder a pane-relative point and every ladder's first test is a
; band, so there is no separate "is this even in the pane" question to get
; wrong.
;
; **ON kern_small IT IS THE FORWARD AND NOTHING ELSE** (SPEC.md 13.8.4): the
; static pages there still act on the press, but a DRIVER's page acts on the
; release on both kernels, so without this edge no button on any driver page
; could ever fire - the press armed and drew it held and nothing came after.
; What kern_small does not get is the kernel's own arm, probe and pressed
; look - that half is the drag's company inside the guard below.
; -----------------------------------------------------------------------------
modc_e_onup:                    ; CPE_ONUP, entered FAR (see kretf_bp)
%ifdef KERN_BIG
    CPWF CWV_UP
%endif
cp_onup_x:
    call kentm_bp                ; KENT: push ax..bp
    call cp_pt                  ; DI/BP = pane origin, CX/DX = pane-relative
    mov ax, DSV_CPUP            ; SPEC.md 13.8.4: a driver page owns its own
    call cp_drv_ev              ; gesture, so the probe below must not run
%ifdef KERN_BIG
    jnc .done
    CPXC os88ui_fire             ; AX = what the press armed, and it is CLEARED
    or ax, ax
    jz .done
    mov bx, ax                  ; BL = the armed control (cp_setdown keeps
    xor al, al                  ; every register)
    call cp_setdown             ; ...upright FIRST and unconditionally, before
                                ; anything acts (SPEC.md 13.8.2)
    mov al, 1                   ; AL = what the RELEASE is over, and nothing
    call cp_pgprobe             ; on the page may act from inside it
    cmp al, bl
    jne .done                   ; a different control, or none: CANCELLED
    call cp_pgact               ; ...and only now does anything happen
%endif
.done:
    call cp_key_apply
    jmp kretf_bp

%ifdef KERN_BIG
; -----------------------------------------------------------------------------
; cp_ondrag_x - W_ONDRAG (SPEC.md 13.8.2): the pointer moved, press still down
; in:  CX = x, DX = y (SCREEN), SI = window ptr; gfx lock held
; out: nothing
;
; The same question cp_onup_x asks at the release, one pass early, so what is
; drawn pressed is exactly what would fire. cp_setdown draws only on a change,
; so a pointer moving INSIDE the control it pressed costs one compare and no
; pixels - which is what makes an edge that arrives per mouse packet
; affordable at all.
; -----------------------------------------------------------------------------
modc_e_ondrag:                  ; CPE_ONDRAG, entered FAR (see kretf_bp)
    cmp word [fdlg_rqcb], cpf_cp_ondrag ; ...AND THE BROWSE DIALOG'S
    jne .drag                   ; COMPLETION (SPEC.md 136.12.1): fdlg_reap
    cmp di, fdlg_name           ; calls the drag edge we handed it, DI = its
    jne .drag                   ; answer - ahead of the wide face's forward,
%ifdef OS88_DRIVERS             ; so both faces' Browse land here - and the
    cmp byte [cp_sel], CP_IBAK  ; Backup page's two (SPEC.md 31.17): the
    jne .brw                    ; chooser is modal, so the page that opened
    jmp cp_bk_done              ; it is the page still selected
.brw:
%endif
    jmp cp_brw_done
.drag:
    CPWF CWV_DRAG
cp_ondrag_x:
    call kentm_bp                ; KENT: push ax..bp
    call cp_pt
    mov ax, DSV_CPDRAG          ; SPEC.md 13.8.4, and cp_onup_x's reasoning
    call cp_drv_ev
    jnc .ddone
    CPXC os88ui_armed
    or ax, ax
    jz .ddone
    mov bx, ax
    mov al, 1                   ; AL = what the pointer is over now, and the
    call cp_pgprobe             ; same: identify only
    cmp al, bl
    je .dset
    xor al, al                  ; off it: nothing is down
.dset:
    call cp_setdown             ; ...which draws only if that CHANGED
.ddone:
    jmp kretf_bp
%endif

; -----------------------------------------------------------------------------
; cp_pt - a SCREEN point to the pane origin and a pane-relative point
; in:  CX = x, DX = y (screen), SI = window ptr
; out: DI = pane left, BP = pane top, CX/DX = pane-relative x/y; AX clobbered
;
; cp_onclick_x's own arithmetic, factored out because three edges now need it
; - which is where a second copy of it would otherwise have been written.
; -----------------------------------------------------------------------------
cp_pt:
    push si
    call cp_crel
    pop si
    sub cx, CP_RX               ; ...and pane-relative, DI the pane left
    add di, CP_RX
    ret

; cp_crel - a SCREEN point to the CONTENT origin and a content-relative point
; in:  CX/DX = x/y (screen), SI = window ptr
; out: DI = content left, BP = content top, CX/DX content-relative; AX, BX, SI
;      clobbered (cp_onclick_x's arithmetic, and cp_pt's first half)
cp_crel:
    mov bx, si                  ; wm_content takes the window in BX
    mov si, dx                  ; SI = the point's y
    call cp_origin
    sub cx, di                  ; CX = content-relative x
    mov dx, si
    sub dx, bp                  ; DX = content-relative y
    ret

; cp_origin - BX = the panel's window -> DI = content left, BP = content top
; (AX and DX as cw_wm_content leaves them: the same two values)
cp_origin:
    call KERNEL_SEG:cw_wm_content
    mov di, ax
    mov bp, dx
%ifdef KERN_BIG
    cmp byte [cs:cp_wide], 0    ; THE ONE PLACE THAT KNOWS THE FACE (SPEC.md
    je .c                       ; 135.3): on the wide one the "content" every
    add di, CPW_HX              ; compact page and edge computes from is the
    add bp, CPW_HY              ; HOSTED origin, so `add di, CP_RX` lands on
    call cp_dwide               ; the hosted pane and the probe, the arm, the
    jnc .c                      ; tick and the key all follow it unchanged -
    sub di, CPW_HX + CP_RX - CPW_PX ; and on a WIDE driver page (135.3.1) it
.c:                             ; lands on the page area's own left edge,
%endif                          ; CPW_PX, so every edge follows THAT instead
    ret

%ifdef KERN_BIG
; -----------------------------------------------------------------------------
; cp_setdown - MOVE the pressed state to control AL (0 = none)
; in:  AL = a control id; DI/BP = pane origin; gfx lock held
; out: nothing (all registers preserved)
;
; The ONE writer of [cp_down], and it draws NOTHING when the state has not
; changed - which is what keeps the tracking edge from repainting the
; controls per mouse packet, a pointer moving INSIDE the control it pressed
; being the common case.
;
; It hands cp_ctlpaint BOTH ids - the one going up as well as the one coming
; down - because a page that draws per control needs to know which two moved,
; and only this routine still knows the outgoing one.
; -----------------------------------------------------------------------------
cp_setdown:
    push ax
    cmp al, [cp_down]
    je .out                     ; (the tail below: pop ax / ret)
    push bx
    mov ah, al                  ; AH = the control coming UP, and AL the one
    xchg ah, [cp_down]          ; going down, written
                                ; ...and INTO cp_ctlpaint, which pops BX and
                                ; AX and returns

; -----------------------------------------------------------------------------
; cp_ctlpaint - redraw the CONTROLS the down state just moved between
; in:  AL = the control now down, AH = the one that was (0 = none, either way)
;      DI = pane left, BP = pane top; gfx lock held
; out: nothing (all registers preserved)
;
; NOT cp_page, and that is the whole point of the routine existing. cp_page is
; the redraw path for a selection MOVE, so it erases the pane first - driving
; the down state through it would white a 200x140 pane and letter it again on
; every press and on every slide across a control while held, which is
; PERFORMANCE.md's double-draw flash introduced by the feature whose argument
; is that it does not flash.
;
; Each page's controls already have a painter of their own, because a click
; changes one control and os88ui_glyph is MEASURED at 4.3-6.4 ms of the field
; machine's time (docs/reports/GLYPH-AND-LINE-COST-2026-09-10.md; the ~35-50ms
; that stood here was the CLIPPED fallback's arithmetic and the whole path is
; fills since SPEC.md 13.15.1). This is the switch over them.
;
; **THE IDS ARE AN ARGUMENT BECAUSE THE DRIVERS PAGE DRAWS PER CONTROL**
; (SPEC.md 31.1.2). Every branch below used to redraw its page's whole control
; set on both edges of every press, which is the same double-draw the header
; above objects to, one level down: os88ui_glyph white-fills its own box
; before it draws a pixel, so a control that did not change still BLINKS. On
; the Drivers page that is four checkboxes at 4.3-6.4 ms each, twice, in front
; of a scroll whose own repaint is the thing the user was waiting for - and
; the two arrows are not even in cp_drv_boxes, so all of it was drawn for a
; control that is not one of them. The pages whose ladders draw a whole set in
; one loop still do; the Drivers page names the two controls that moved.
; -----------------------------------------------------------------------------
; (cp_setdown, above, is its one caller and RUNS IN, having pushed AX and
; BX: cp_ctlpaint is cp_setdown's back half - its local `.paint` - since
; driver size pass 2: a call, a return and a push pair fewer on every press
; edge, -10)
.paint:                         ; cp_ctlpaint
    mov bx, ax                  ; BL = coming down, BH = going up - banked
                                ; because AL is about to be the page
    mov [cp_only], bh           ; --- the one coming UP, and nothing else
    or bh, bh                   ; (SPEC.md 31.1.3). Zero is "no control", not
    jz .down                    ; "all of them", so it draws nothing at all
    call cp_ctlgroup
.down:
    mov [cp_only], bl           ; --- then the one going DOWN
    or bl, bl
    jz .done
    call cp_ctlgroup
.done:
    mov word [cp_only], 0       ; ...and back to "all", which is what every
                                ; other caller of these painters wants - and
                                ; [cp_skip] with it, the next byte
    pop bx
.out:                           ; (the no-change exit, AX pushed)
    pop ax
    ret

; -----------------------------------------------------------------------------
; cp_ctlgroup - the current page's control set, filtered by [cp_only]
; in:  [cp_only] = the one control wanted; DI/BP = pane origin; lock held
; out: nothing (all registers preserved)
;
; This was cp_ctlpaint's whole body, and the split is the fix: it walks the
; page's controls and each one asks cp_skipset whether it is the one, so the
; walk is cheap and only the control that moved is DRAWN. A page's set is
; three or four glyphs and a glyph is 4.3-6.4 ms of the field machine's time
; (measured, docs/reports/GLYPH-AND-LINE-COST-2026-09-10.md - PERFORMANCE.md
; Set 83's 24-34 ms was the CLIPPED fallback SPEC.md 13.15.1 deleted), which
; is what made "redraw them all on both edges of a press" a visible blink of
; the whole group.
; -----------------------------------------------------------------------------
cp_ctlgroup:
    push ax
    push si
%ifdef KERN_BIG
    push bx                     ; a CPBTN painter hands BX back as its fields'
%endif                          ; address, and cp_setdown's BL is read after
    mov al, [cp_sel]
    cmp al, CP_ITEMS
    jae .out                    ; a DRIVER's page (SPEC.md 31.9) draws its own
    call cp_entry
    call [cs:si + cp_items + CP_I_CTLS]
.out:
%ifdef KERN_BIG
    pop bx
%endif
    pop si
    pop ax
cp_ret:
    ret

; The pages' CONTROL painters, CP_I_CTLS - the ones that are more than one
; routine. Each page's paint ends on its own, so a press redraws the very
; controls a paint drew and no second list of them can drift.
cp_time_ctls:
    call cp_timechk             ; the two checks...
    xor al, al
    call cp_timebtn             ; ...and the two buttons
    mov al, 1
    jmp cp_timebtn
cp_drv_ctls:
    mov al, [cp_only]           ; the Drivers page got here first (SPEC.md
    jmp cp_drv_ctl1             ; 31.1.2) and already draws one control by id
cp_snd_ctls:
    call cp_snd_radios          ; the three tiers...
    jmp cp_snd_test             ; ...and the Test button
cp_vid_ctls:
    call cp_vid_btn             ; Activate...
%ifdef KERN_BIG
    call cp_vid_fc              ; ...Force Color's glyph (SPEC.md 31.10.4)...
    call cp_vid_mode            ; ...and the three arrangement radios
    jmp cp_pc1_glyphs
%else
    jmp cp_vid_mode
%endif
%ifdef OS88_THEME
cp_thm_ctls:
    call cp_thm_radios          ; the whole group: a radio glyph is one
    call cp_thm_btn             ; os88ui_glyph_f, and the two buttons
    jmp cp_thm_cust_btn
%endif



; -----------------------------------------------------------------------------
; cp_pgprobe - run the current page's ladder to IDENTIFY (SPEC.md 13.8.3)
; in:  AL = the mode wanted (1 = identify only, 2 = the press, where a row or
;      a field still selects), DI/BP = pane origin, CX/DX = pane-relative pt
; out: AL = the control id the ladder landed on (0 = none); AH clobbered
;
; The ladder is the hit test, and this is how it is asked rather than told.
; [cp_probe] is cleared on the way out on EVERY path, because a page left
; probing would take no clicks at all for the rest of the session - which is
; why it is here and not two stores at each of the three call sites.
; -----------------------------------------------------------------------------
cp_pgprobe:
    mov ah, al                  ; AH = the mode, banked past the pane gate
    mov byte [cp_ctlid], 0
    ; --- THE PANE GATE, which used to be the DISPATCH's ---------------------
    ; cp_onclick_x tested `cx >= CP_DIVX` before ever reaching a page, so no
    ; ladder tests its own x unless it has two columns - cp_sched_click tests
    ; the y and nothing else. That was sound while the only caller was a click
    ; INSIDE the window, and it stops being sound the moment a RELEASE can land
    ; anywhere on the screen (SPEC.md 13.7). Without this, releasing over the
    ; item list at a mode row's height changed the mode.
    ;
    ; Signed compares throughout: the gutter between the divider and the pane
    ; is legitimately NEGATIVE here (cp_onclick_x says so), and a release
    ; outside the window is negative by hundreds.
    cmp cx, CP_DIVX - CP_RX
    jl .none
    cmp cx, CP_CW - 1 - CP_RX
    jg .none
    test dx, dx
    jl .none
    cmp dx, CP_CH - 1
    jg .none
    mov [cp_probe], ah
    call cp_item_click
    mov byte [cp_probe], 0
    mov al, [cp_ctlid]
    ret
.none:
    xor al, al
    ret

; -----------------------------------------------------------------------------
; cp_pgact - run it for real, on control AL of the current page
; in:  DI/BP = pane origin, CX/DX = the point that resolved to it
; out: nothing kept; the page may repaint or destroy things
; -----------------------------------------------------------------------------
cp_pgact:
    mov byte [cp_probe], 0      ; belt to cp_pgprobe's braces: this is the one
    jmp cp_item_click           ; path that must not be probing, and the store
                                ; is two bytes

%endif

; -----------------------------------------------------------------------------
; cp_entry - item index -> item record
;
; in:  AL = item index (0..CP_ITEMS-1)
; out: SI = the record's OFFSET in cp_items, so a field is
;      [cs:si + cp_items + CP_I_*] - the table is in the image (SPEC.md 2.8.6),
;      and naming it in the operand is what lets os88ovlchk see the cs:
; clobbers: nothing else (flags only)
; A byte multiply by CP_ISTRIDE: AH is free, and DX is not touched by one.
; -----------------------------------------------------------------------------
cp_entry:
    push ax
    mov ah, CP_ISTRIDE
    mul ah
    xchg si, ax
    pop ax
    ret

; =============================================================================
; Pages a DRIVER owns (SPEC.md 31.9)
;
; The item list is the five static rows plus one row per loaded driver that
; publishes DSV_CPNAME - so a page exists exactly while its driver is
; attached, which is not arranged anywhere: it falls out of the publication
; slot being cleared at detach.
;
; The pane origin cannot travel in BP for a driver page, because BP is the
; dispatcher's selector, so the ABI moves the pane top to DX:
;
;   paint   DI = pane left, DX = pane top
;   click   DI = pane left, DX = pane top, CX = rel x, BX = rel y
;
; Everything else is a package callback's rules: the gfx lock is HELD, ES is
; KERNEL_SEG, and the page must never take the lock or repaint another window.
; =============================================================================

; -----------------------------------------------------------------------------
; cp_v2r - a VISIBLE list ordinal -> the RECORD it names (SPEC.md 31.10.1)
;
; in:  AL = the ordinal, 0 = the top row on screen
; out: AL = the record index
; clobbers: AL (the output), flags
;
; THE ONE PLACE THE TWO SPACES MEET, and that is the whole design. cp_list
; draws ordinals and cp_pick returns one; [cp_sel], cp_entry, cp_item_name,
; cp_item_paint, cp_item_click and cp_drv_item all name records. Keeping a
; second opinion about which is which - which is what indexing cp_items by a
; drawn position was - is what made a hidden row have to be LAST.
;
; Statics come first and may be hidden, so those are WALKED against
; [cp_hide]'s bits; driver pages follow and never are, so past them the answer
; is arithmetic. [cp_nst] is the count of statics actually shown, which is
; what makes that second half one subtraction and one addition.
;
; IT CANNOT FAIL AND ANSWERS NO CF. Both callers bound the ordinal with
; cp_nitems before they ask, so there is always such a row; the CP_ITEMS test
; in the walk is the terminator that keeps a caller's arithmetic mistake
; inside the table rather than a contract anybody reads.
; -----------------------------------------------------------------------------
cp_v2r:
    cmp al, [cp_nst]
    jae .drv                    ; past every shown static: a driver's page
    push bx                     ; (which needs neither register: driver size
    push cx                     ; pass 2, -2 and two push pairs off its rows)
    mov ch, al                  ; CH = the ordinal wanted
    xor bx, bx                  ; BL = the record, BH = ordinals counted
    mov cl, [cp_hide]           ; CL = the hidden bits, record BL's lowest
.scan:
    cmp bl, CP_ITEMS
    jae .hit                    ; the terminator (see above)
    shr cl, 1                   ; records 8+ are always visible (31.16): by
    jc .next                    ; then CL has shifted out to 0. Hidden: it
                                ; takes no ordinal
    cmp bh, ch
    je .hit
    inc bh
.next:
    inc bl
    jmp short .scan
.hit:
    mov al, bl
    pop cx
    pop bx
    ret
.drv:
    sub al, [cp_nst]            ; the driver's own ordinal...
    add al, CP_ITEMS            ; ...is a record past the end of the table
    ret

; -----------------------------------------------------------------------------
; cp_nitems - how many rows the list has right now
; in:  nothing
; out: AL = the count
; clobbers: AL (the output), flags
; -----------------------------------------------------------------------------
cp_nitems:
%ifdef OS88_DRIVERS
    mov al, 0xFF                ; drv_cp_count: an ordinal no class can be, so
    CPXC drv_cp_class_x          ; the walk runs out and AL is the tally
    add al, [cp_nst]
%else
    mov al, [cp_nst]            ; ...and no class publishes a page here
%endif
    ret

; -----------------------------------------------------------------------------
; cp_drv_item - is this row a driver's page?
; in:  AL = row index
; out: CF = 0 and AL = the owning class; CF = 1 = a static row, AL untouched
; clobbers: AL (on a hit), flags
; -----------------------------------------------------------------------------
cp_drv_item:
    cmp al, CP_ITEMS            ; the static/driver boundary is a RECORD-space
    jb .static                  ; question, so it is the table's length and
    sub al, CP_ITEMS            ; not the count of rows on screen
%ifdef OS88_DRIVERS
    CPXC drv_cp_class_x          ; CF=1 if the driver went away under us
%else                           ; (kern_small: the refusing stub, CF = 1)
    call COLD_SEG:drvf_drv_cp_class
%endif
    jc .gone
.static:                        ; (`jb` arrives with CF = 1)
    ret
.gone:
    add al, CP_ITEMS            ; hand back the ROW index, not the rebased
    stc                         ; one (add clears CF): a CF=1 answer carrying
    ret                         ; the rebased index read as "static row 5 ->
                                ; dispatch the Scheduler page", and the
                                ; consumers below could not tell

; -----------------------------------------------------------------------------
; cp_r2v - a RECORD -> the visible list ORDINAL that names it, cp_v2r's inverse
;
; in:  AL = the record index
; out: AL = the ordinal, 0 = the top row on screen; CF = 1 if the record is
;      HIDDEN and has no ordinal at all, and AL is then untouched
; clobbers: AL (the output), flags
;
; DERIVED rather than remembered, and that is the whole reason it exists.
; SPEC.md 31.1.4 wants the ordinal the selection is LEAVING, and the obvious
; way to have it is a byte written beside [cp_sel] - which goes stale the
; moment a driver comes up or goes down, because that is exactly when the
; mapping cp_v2r implements changes. A record is the durable name (SPEC.md
; 31.10.1's whole point); an ordinal is a view of it, so it is computed from
; the view.
;
; It walks cp_v2r rather than re-implementing the hide test: CP_ITEMS is under
; sixteen, this is arithmetic with no drawing in it, and one walker that can
; disagree with another is what SPEC.md 31.10.1 is about.
; -----------------------------------------------------------------------------
cp_r2v:
    push bx
    push cx
    mov bh, al                  ; BH = the record wanted
    call cp_nitems
    mov cl, al                  ; CL = how many ordinals there are
    xor ch, ch                  ; CH = the one being tried
.scan:
    cmp ch, cl
    jae .miss
    mov al, ch
    call cp_v2r
    cmp al, bh
    je .hit
    inc ch
    jmp short .scan
.miss:                          ; (jae: CF = 0)
    mov ch, bh                  ; hidden: no ordinal names it, AL = the record
    cmc                         ; CF = 1
.hit:                           ; (je: CF = 0) - one tail, driver size pass 2
    mov al, ch
    pop cx
    pop bx
    ret

; -----------------------------------------------------------------------------
; cp_item_name - one row's list name
; in:  AL = row index
; out: SI -> a NUL string in the KERNEL segment, always
; clobbers: SI (the output), flags
; -----------------------------------------------------------------------------
cp_item_name:
    push ax
    call cp_drv_item
    jc .static
%ifdef OS88_DRIVERS             ; (kern_small: cp_drv_item never answers
    call cp_drv_name            ; CF = 0, there being no driver layer)
    pop ax                      ; staged into cp_sbuf, so font_run can read it
    ret
%endif
.static:
    cmp al, CP_ITEMS            ; a vanished driver's row has no name; the
    jae .gone                   ; empty string letters as a blank row
    call cp_entry
    CPSTAGEX cp_items + CP_I_NAME ; staged: the name is the image's (2.8.6)
    pop ax
    ret
.gone:
    CPSTAGE cp_s_gone
    pop ax
    ret

%ifdef OS88_DRIVERS
; -----------------------------------------------------------------------------
; cpg_line - CPG_LINE: the selected WIDE driver page's own header line
; out: CF = 0, AX:SI = the NUL string after its page name, in the driver's
;      segment; CF = 1 none. Every other register kept (SPEC.md 31.9.4)
; -----------------------------------------------------------------------------
cpg_line:
    call cp_dwide               ; CF = 1: wide face, a driver page with the bit
    jnc .none
    push bx
    push cx
    push di
    push es
    mov al, [cp_sel]
    call cp_drv_item
    jc .no
    call cp_clssvc              ; ES:DI = the published table
    jc .no
    mov si, [es:di+DSV_CPNAME]
    or si, si
    jz .no
    call cp_dfseg               ; ES = the driver's own segment
    jz .no
    mov cx, DRV_CPNSZ + 1       ; skip the name: bounded, it is the driver's
.n:
    mov al, [es:si]
    inc si
    or al, al
    loopnz .n
    jnz .no                     ; no NUL inside the bound: no line
    cmp byte [es:si], 1         ; empty: CF = 1 (a 0 byte)
    jc .no
    mov ax, es                  ; AX = the segment again: the walk spent AL
    clc
    CP_SKIPNC1                  ; (over the stc: CF = 0 just set)
.no:
    stc
    pop es
    pop di
    pop cx
    pop bx
    ret
.none:
    stc
    ret

; cp_dfseg - class AL's dispatch segment (drv_fseg) into ES, and ZF = 1 when
; it is 0 (no driver). Clobbers AX and DI (DI = ES); for the two readers of a
; driver's own DSV_CPNAME string, above and below (kern_mega size pass 3)
cp_dfseg:
    cbw                         ; AL = the class, 1..DRVC_MAX
    xchg di, ax
    shl di, 1
    shl di, 1
    mov es, [di + drv_fseg - 4]
    mov di, es
    or di, di
    ret

; -----------------------------------------------------------------------------
; cp_drv_name - a driver class's page name, staged (SPEC.md 31.9)
; in:  AL = class
; out: SI -> cp_sbuf, a NUL string in the kernel segment ('' if none)
; clobbers: SI (the output), flags
;
; It was driver.inc's drv_cp_name, RESIDENT, with a 12-byte .bss buffer of
; its own - for a name only this image ever draws. It stages into cp_sbuf
; now, like every other name the list letters (kernel size pass 8), so the
; buffer and the body both left the kernel.
; -----------------------------------------------------------------------------
cp_drv_name:
    push ax
    push cx
    push di
    push es
    mov si, cp_sbuf             ; '' unless a PUBLISHED class names a page
    mov byte [si], 0
    call cp_clssvc              ; ES:DI = this class's published table
    jc .out
    mov cx, [es:di+DSV_CPNAME]  ; the driver's own pointer, in ITS segment -
                                ; which is not ES for class 1, whose table is
                                ; the kernel's copy, so it is read below
    jcxz .out
    call cp_dfseg               ; ...whose segment is the dispatch half - 0
    jz .out                     ; between drv_release's two clears
    mov di, si
    mov si, cx
    mov cx, DRV_CPNSZ - 1
.c:
    mov al, [es:si]             ; ES:SI (the driver's) -> DS:DI (ours)
    inc si
    mov [di], al
    inc di
    or al, al
    loopnz .c
    mov byte [di], 0            ; the bound was hit: terminate what was copied
    mov si, cp_sbuf
.out:
    pop es
    pop di
    pop cx
    pop ax
    ret
%endif

; -----------------------------------------------------------------------------
; cp_item_paint / cp_item_click - dispatch the SELECTED row's page
; in:  [cp_sel] = the row - every caller's, so it is read here rather than
;      passed - DI = pane left, BP = pane top (+ CX/DX = the click,
;      content-relative, for the click half)
; out: nothing
; clobbers: whatever the page clobbers
;
; A DRIVER's page is cp_drv_ev's: the paint and the click are two more cells
; of the one published table, and its argument shuffle serves both - the
; paint half of the ABI reads DI and DX alone (31.9), so the BX it is also
; handed is nobody's.
; -----------------------------------------------------------------------------
cp_item_paint:
    call kentm_bp                ; KENT: push ax..bp
%ifdef KERN_BIG
    call cp_tickset             ; the gate ticks a driver page that asks (31.9.4)
%endif
    mov ax, DSV_CPPAINT
    call cp_drv_ev
    jnc .done                   ; a driver's page (or one that just went)
    mov al, [cp_sel]
    cmp al, CP_ITEMS            ; a vanished driver's row paints nothing -
    jae .done                   ; unreachable while cp_drv_gone_x clamps
    call cp_entry               ; [cp_sel] at detach, and checked anyway
    push si
    ; THE HEADING IS THE LIST NAME (SPEC.md 31.9), so it is drawn HERE, once,
    ; for every static page, rather than by eight page bodies each naming its
    ; own string. A page is entered with the heading drawn and the pen black.
    call cp_black               ; (the pen first, for both faces: driver size
%ifdef KERN_BIG                 ; pass 2, -5)
    cmp byte [cs:cp_wide], 0    ; ...and HOSTED it has none: the wide face's
    jne .headed                 ; header strip names the page (SPEC.md 135.3)
%endif
    CPSTAGEX cp_items + CP_I_NAME
    mov cx, CP_PMX
    mov dx, CP_PHY
    call cp_runp
%ifdef KERN_BIG
.headed:
%endif
    pop si
    call [cs:si + cp_items + CP_I_PAINT]
.done:
    jmp kretm_bp

cp_item_click:
    call kentm_bp                ; KENT: push ax..bp
    mov ax, DSV_CPCLICK
    call cp_drv_ev
    jnc .done
    mov al, [cp_sel]
    cmp al, CP_ITEMS            ; a vanished driver's row refuses the click
    jae .done                   ; (same reasoning as cp_item_paint's guard)
    call cp_entry
    call [cs:si + cp_items + CP_I_CLICK]
.done:
    jmp kretm_bp

; -----------------------------------------------------------------------------
; cp_drv_ev - forward a RELEASE or a DRAG to a driver's page (SPEC.md 13.8.4),
;             and its paint and click for cp_item_paint/cp_item_click
; in:  AX = the DSV_CP* cell - the WHOLE word, because it is banked in
;      SI and cp_pt leaves rubbish in AH - DI = pane left, BP = pane top,
;      CX/DX = pane-relative x/y
; out: CF = 1 if this page is not a driver's, in which case nothing was called
;      and the caller owes its own handling; CF = 0 = forwarded (or the driver
;      published no cell, which is the same thing to the caller)
;
; A DRIVER PAGE OWNS ITS WHOLE GESTURE and the kernel's probe machinery does
; not reach into it: [cp_probe] is a kernel byte, a driver's ladder has never
; heard of it, and a driver told to "identify" would ACT. That is not a
; hypothetical - it is what SPEC.md 13.8.3's conversion did to these two pages
; for a release, and the reason a hard disk could still be mounted from the
; press while every static page had stopped.
;
; So the two edges are handed over verbatim instead, and the driver does what
; a package window does: os88ui_arm on the press, os88ui_fire on the release,
; os88ui_armed on the drag, and its own control painter for the pressed look.
; cp_item_click's argument shuffle exactly, because the ABI is the same one.
; -----------------------------------------------------------------------------
cp_drv_ev:
    call kentm_bp                ; KENT: push ax..bp
    mov si, ax                  ; SI = the DSV_* cell wanted, banked across
    mov al, [cp_sel]            ; cp_drv_item's own use of AL
    call cp_drv_item
    jc .no                      ; a static page, or a driver that went away
    mov bx, dx                  ; BX = the pane-relative y...
    mov dx, bp                  ; ...DX the pane top, CX already the x
%ifdef KERN_BIG
    call cp_drv_sz              ; ...or, for a paint or a tick, CX/BX = the
%endif                          ; pane's SIZE (SPEC.md 31.9.4)
    push es
    push si
    mov si, di                  ; SI = pane left, banked past drv_cls_svc
    call cp_clssvc              ; ES:DI = the class's table, in place
    pop bp                      ; BP = the cell (pushed as SI above)
    jc .noes
    mov bp, [es:bp+di]          ; BP = the published proc, 0 = not wanted.
                                ; THE OVERRIDE IS LOAD-BEARING (SPEC.md 1):
                                ; [bp+di] defaults to SS, LOW_SEG here, and
                                ; read a task stack it answers 0 - which looks
                                ; exactly like a driver that did not publish
.noes:                          ; the cell
    pop es                      ; (pop writes no flag)
    jc .yes                     ; the class went: nothing to call, and the
                                ; caller must still not run the static path
    mov di, si
    or bp, bp
    jz .yes
%ifdef KERN_BIG
    call cp_drv_win             ; SI = the panel's window, on every call (31.9.4)
%endif
%ifdef OS88_DRIVERS             ; (cp_drvcall's door, written at its one call -
    CPXC drv_cp_call_x          ; driver size pass 2, -4)
%else                           ; (kern_small: driver.inc's refusing stub)
    call COLD_SEG:drvf_drv_cp_call
%endif
.yes:
    clc
.no:
.out:
    jmp kretm_bp

%ifdef KERN_BIG
; -----------------------------------------------------------------------------
; cp_drv_win - SI = the Control Panel's window (0: no panel); every other
;              register kept, AL (the dispatcher's CLASS) above all
; cp_drv_sz  - a driver page call's SIZE (SPEC.md 31.9.4)
;   in:  SI = the DSV_* cell. out: for DSV_CPPAINT and DSV_CPTICK, CX = the
;        pane's width and BX = its height - the compact pane, which is also
;        the HOSTED one, or the wide face's whole page area for a wide page
;        (cp_dwide); for any other cell nothing changed
; -----------------------------------------------------------------------------
cp_drv_win:
    push ax
    push di
    xor si, si
    CPXC cp_live                ; DI = the panel's record (spends AL)
    jc .r
    mov si, [di+I_WIN]
.r:
    pop di
    pop ax
    ret

cp_drv_sz:
    cmp si, DSV_CPPAINT
    je .sz
    cmp si, DSV_CPTICK
    jne .r
.sz:
    mov cx, CP_CW - CP_RX       ; 222 x 132: the compact pane from DI, and the
    mov bx, CP_CH               ; hosted one (cp_origin moves only its origin)
    call cp_dwide
    jnc .r
    push si                     ; a wide page: to the content's right edge,
    call cp_drv_win             ; and down to the status line's rule (135.3.1)
    mov cx, [si+W_W]
    sub cx, 2 + CPW_PX
    mov bx, [si+W_H]
    sub bx, TITLE_H + 1 + CPW_STH + 1 + CPW_BY
    pop si
.r:
    ret

; -----------------------------------------------------------------------------
; cp_dhdr - a driver class's image HEADER (SPEC.md 51.1), read in place
; in:  AL = a class (1..DRVC_MAX). out: CF = 0 and ES:BX = the header;
;      CF = 1 no driver. Keeps every other register
;
; Through the class's dispatch pointer, which names PKG_DISP in the image -
; DRV_HMA_ORG + PKG_DISP for a driver in the HMA - so the header is that
; pointer less PKG_DISP whichever it is (hiber.inc's OS88_DRV_WAKES read)
; -----------------------------------------------------------------------------
cp_dhdr:
    push ax
    cbw                         ; AL = the class, 1..DRVC_MAX
    xchg bx, ax
    shl bx, 1
    shl bx, 1
    les bx, [bx + drv_fptr - 4]
    sub bx, PKG_DISP
    mov ax, es
    cmp ax, 1                   ; CF = 1 iff the segment is 0: none
    pop ax
    ret

; -----------------------------------------------------------------------------
; cp_dwide - CF = 1: the wide face is up and the SELECTED page is a driver's
;            whose header says OS88_DRV_CPWIDE (SPEC.md 31.9.4, 135.3.1).
;            Keeps every register
; cp_dtick - CF = 0: record AL is a driver's page that publishes DSV_CPTICK -
;            a cell past DSV_FLOOR, so read only after the header's +15
;            length says the table holds it (51.2). DRVC_SOUND's table is
;            the kernel's DSV_SIZE copy, so its page (it has none) cannot
;            tick. Keeps every register
; -----------------------------------------------------------------------------
cp_dwide:
    push ax
    push bx
    push es
    cmp byte [cs:cp_wide], 0
    je .no
    mov al, [cp_sel]
    call cp_drv_item            ; AL = the class; CF = 1 a static page
    jc .no
    call cp_dhdr
    jc .no
    test byte [es:bx + DRV_H_WAKES], DRV_CPW_BIT
    jz .no
    stc
    SKIPCY1                     ; (over the clc: CF = 1 just set)
.no:
    clc
    pop es
    pop bx
    pop ax
    ret

cp_dtick:
    push ax
    push bx
    push di
    push es
    call cp_drv_item            ; AL = the class; CF = 1 a static page
    jc .r
    cmp al, DRVC_SOUND + 1      ; CF = 1: the sound class
    jc .r
    call cp_dhdr
    jc .r
    mov ah, [es:bx + DRV_H_DSV]
    and ah, 0x3F
    cmp ah, DSV_CPTICK + 2      ; CF = 1: a table that ends before the cell
    jc .r
    call cp_clssvc              ; ES:DI = the table, in place
    jc .r
    cmp word [es:di + DSV_CPTICK], 1   ; CF = 1 iff 0: not published
.r:
    pop es
    pop di
    pop bx
    pop ax
    ret

; cp_tickset - [cp_tickp] follows the page being painted (SPEC.md 31.9.4): a
; driver page with a tick names its record, and any other page gives the gate
; back to Date/Time - unless a Display Test holds it (135.9.4). Keeps all
cp_tickset:
    push ax
    mov al, [cp_sel]
    call cp_dtick
    jnc .set
    mov al, CP_ITIME
    cmp byte [cp_tickp], CP_IVID
    je .r
.set:
    mov [cp_tickp], al
.r:
    pop ax
    ret
%endif

; (cp_drv_gone_x was here. It is RESIDENT now, above the .modc switch, because
; drv_shutdown calls it after cp_flush_close has dropped this image - SPEC.md
; 2.8. It kept its behaviour and lost its cp_drv_item call, which would have
; been a near call across the boundary.)

%ifdef KERN_BIG
; -----------------------------------------------------------------------------
; cp_ctl - a page ladder reports which control it landed on (SPEC.md 13.8.3)
; in:  AL = this site's control id, unique within its page - or 0 for a site
;      that is not an armable control and SELECTS instead
; out: CF = 1 while PROBING, and the caller must return without acting;
;      CF = 0 to act. Every register preserved.
;
; Three instructions and about seven bytes at each of the twelve action sites,
; which is the whole cost of turning five act-on-the-press ladders into five
; identify-or-act ones. The id is per PAGE and needs no page number beside it:
; changing the page needs a click in the item list and the button is already
; down, so [cp_sel] cannot move between the press and the release.
;
; **AN ID OF 0 IS THE THIRD SPECIES**, hd_ctl's exactly (SPEC.md 13.8.4): a
; selecting site acts on the PRESS - a safe prefix action keeps it
; (SPEC.md 13.6) - and reports nothing at all, so the drag and the release
; find it and return. Two of those sites shipped with no cp_ctl call whatever,
; which meant they acted on every pass instead of on none.
; -----------------------------------------------------------------------------
cp_ctl:
    cmp byte [cp_probe], 0
    je .act                     ; (CF = 0: a compare with 0 never borrows)
    or al, al
    jz .sel                     ; not an armable control: nothing to report
    mov [cp_ctlid], al
.no:                            ; (also the gate's cpg_none: keep it the two
    stc                         ; instructions it is)
.act:
    ret
.sel:
    cmp byte [cp_probe], 2      ; ...and it still selects on the press
    jne .no
    ret                         ; (equal: CF = 0)

; cp_ctli - cp_ctl for control AL + 1, AL kept: a row whose value is 0-based
; and whose id is 1-based (`dec` writes no CF, so cp_ctl's answer stands)
cp_ctli:
    inc al
    call cp_ctl
    dec al
    ret

; -----------------------------------------------------------------------------
; cp_dnbtn / cp_dnglyph - OR the pressed flag in if control AL is the one down
;   cp_dnbtn   in: AL = the id, DI = os88ui_btn's flag word    -> DI
;   cp_dngly   in: BH = the id, AX = os88ui_glyph's argument   -> AL
; out: as named; every other register preserved
;
; Two entries because the two controls take their flags in different registers
; - DI for the button, AL beside the index for the glyph (SPEC.md 20.5.1's own
; asymmetry, which exists because every page is already holding the pane's
; left edge in DI). And the GLYPH's id arrives in BH rather than AL for the
; reason its own header gives: AL is the argument, so it cannot also be the
; question. BH is free at all six glyph sites; AL is free at all three button
; ones.
;
; "Is it the one drawn pressed?" is one compare against [cp_down], written at
; each entry - the painters' half, so what is on the glass follows [cp_down]
; on a full page paint as well as on an edge. The id space is PER PAGE, so it
; needs no page number beside it, the same reason cp_ctl does not. It was
; cp_isdown, a routine of its own these two alone called (driver size pass 2:
; -11, and a call, a return and a push pair off every control a page draws).
; cp_dngly joins cp_skipset past its `push ax`, its own standing in for it.
; -----------------------------------------------------------------------------
cp_dngly:
    cmp bh, [cp_down]
    jne .up
    or al, OS88UI_GDOWN
.up:
    push ax                     ; cp_skipset's own push, made here...
    mov al, bh
    jmp short cp_skipset.id     ; ...so it joins past it, and pops it

cp_dnbtn:
    cmp al, [cp_down]
    jne cp_skipset              ; ...and AL is still the id (SPEC.md 31.1.3)
    or di, OS88UI_DOWN

; -----------------------------------------------------------------------------
; cp_skipset - arm the next control emit's skip, if [cp_only] names another
; in:  AL = this control's id
; out: [cp_skip]; all registers preserved (flags aside)
;
; Called from cp_dnbtn and cp_dngly because between them they run immediately
; before every control this window draws, and they are the only two that know
; which control it is - the id reaches them for the pressed look and is spent
; twice rather than threaded to a second place that could disagree.
; -----------------------------------------------------------------------------
cp_skipset:
    push ax
.id:                            ; (cp_dngly joins here, AX pushed and AL the id)
    mov ah, [cp_only]
    or ah, ah
    jz .want                    ; 0 = every control, which is what a full page
    cmp ah, al                  ; paint and every setting change leave it at
.want:                          ; ZF = 1: draw it. A `mov` writes no flag, so
    mov byte [cp_skip], 0       ; the store is the answer's for both, and a
    je .out                     ; skip is the one byte more - so [cp_skip] is
    inc byte [cp_skip]          ; only ever 0 or 1, which cp_gemit's `shr` reads
.out:
    pop ax
    ret
%endif

; -----------------------------------------------------------------------------
; cp_pick - hit-test the item list
;
; in:  DX = content-relative click y
; out: CF = 0 and AL = item index if the click landed on a row,
;      CF = 1 (AL undefined) above the first row or below the last
; clobbers: nothing else
; Rows are contiguous: row i covers CP_I0Y + i*CP_IROWH for CP_IROWH rows,
; so the bar's 12 drawn rows plus the 2px gap under it all select the item.
; The x coordinate is not tested - the caller has already established that
; the click is in the left pane, and the whole pane width selects.
; -----------------------------------------------------------------------------
cp_pick:
%ifdef DOCK_OPT
    push bx
    push dx
    sub dx, CP_I0Y
    jl .miss                    ; signed: above the first row
    mov ax, dx
    mov bl, CP_IROWH
    div bl                      ; AL = the ROW on screen
    mov bh, al
    call cp_lvis                ; AL = how many rows are shown (31.1.5)
    cmp bh, al
    jae .miss                   ; below the last one: no item
    mov al, bh
    add al, [cp_ltop]           ; ...and the ORDINAL that row shows: a row
    CP_SKIPNC1                  ; and a top under 256 carry nothing, so
.miss:                          ; CF = 0 here and the skip steps over stc
    stc
.done:
    pop dx
    pop bx
    ret

; -----------------------------------------------------------------------------
; cp_lvis - how many list rows are SHOWN (SPEC.md 31.1.5)
; out: AL = the count; CF = 1 the list scrolls (and AL = CP_LVIS)
; clobbers: AL (the output), flags
; -----------------------------------------------------------------------------
cp_lvis:
    call cp_nitems
    cmp al, CP_LALL + 1         ; CF = 1 it all fits...
    cmc                         ; ...so CF = 1 it scrolls
    jnc .ret
    mov al, CP_LVIS             ; (a mov writes no flags)
.ret:
    ret

; cp_lrow - list ORDINAL AL -> the ROW it is drawn on; CF = 1 off the screen.
; clobbers: AL (the output), flags
cp_lrow:
    push bx
    sub al, [cp_ltop]
    jb .off                     ; CF = 1: above the rows shown
    mov bl, al
    call cp_lvis
    cmp bl, al                  ; CF = 1: on the screen...
    mov al, bl                  ; (a mov writes no flags)
    cmc                         ; ...so CF = 1 at or past the rows shown
.off:                           ; (driver size pass 2: one tail, -5)
    pop bx
    ret

; -----------------------------------------------------------------------------
; cp_lfix - keep [cp_ltop] inside the list, and a selection made from outside
;           the panel in view (SPEC.md 31.1.5)
; out: nothing (all registers preserved)
; -----------------------------------------------------------------------------
cp_lfix:
    push ax
    push bx
    call cp_nitems
    sub al, CP_LVIS             ; AL = the largest top there can be, SIGNED
    cmp al, CP_LALL - CP_LVIS   ; (the list is far short of 128 rows)...
    jg .scroll
    xor al, al                  ; ...or it fits: nothing is scrolled
.scroll:
    cmp [cp_ltop], al
    jbe .sel
    mov [cp_ltop], al           ; a driver went away under the scroll
.sel:
    mov al, [cp_sel]
    cmp al, [cp_lsel]
    je .out                     ; the list has shown this selection already
    mov [cp_lsel], al
    call cp_r2v                 ; AL = its ordinal
    jc .out
    cmp al, [cp_ltop]
    jb .top                     ; above the rows shown: it becomes the top
    mov bh, al
    call cp_lvis
    add al, [cp_ltop]
    cmp bh, al
    jb .out                     ; already shown
    mov al, bh                  ; below them: it becomes the bottom row
    sub al, CP_LVIS - 1
.top:
    mov [cp_ltop], al
.out:
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; cp_lscroll - a left-pane press on the arrows' row, while the list scrolls
; in:  CX/DX = content-relative press, DI/BP = content origin; lock held
; out: CF = 1 the press was the arrows' (acted on or refused), CF = 0 not
;
; ONE ROW A PRESS, and the pane is repainted whole: every row moved, which is
; the one whole-pane repaint a scroll honestly owes (SPEC.md 31.1.1). A greyed
; arrow refuses through the predicate that greyed it (SPEC.md 47 rule 2).
; -----------------------------------------------------------------------------
cp_lscroll:
    push ax
    call cp_lvis
    jnc .no                     ; nothing scrolls: the row is a list row
    cmp dx, CP_LAY
    jl .no
    xor al, al                  ; the up arrow's cell...
    cmp cx, CP_LAX0
    jl .yes
    cmp cx, CP_LAX0 + CP_DSW - 1
    jle .go
    inc al                      ; ...or the down one's
    cmp cx, CP_LAX1
    jl .yes
    cmp cx, CP_LAX1 + CP_DSW - 1
    jg .yes
.go:
    call cp_larrowok
    jc .yes                     ; greyed: nothing to scroll to
    shl al, 1                   ; 0 up / 1 down -> -1 / +1
    dec ax
    add [cp_ltop], al
    call cp_list
.yes:
    stc
    SKIPCY1                     ; (over the clc: CF = 1 just set)
.no:
    clc
    pop ax                      ; (a pop writes no flags)
    ret

; cp_larrowok - may list arrow AL (0 up / 1 down) be used? CF = 1 no.
; Every register preserved. gfx_pen_cf's convention (see cp_drv_arrowok).
cp_larrowok:
    push ax
    or al, al
    jnz .dn
    cmp byte [cp_ltop], 1       ; CF = 1 at the top
    pop ax
    ret
.dn:
    call cp_nitems              ; AL = the rows...
    sub al, [cp_ltop]           ; ...from the top one down, and [cp_ltop] is
    cmp al, CP_LVIS + 1         ; always a row: CF = 1 when all of them are
    pop ax                      ; already shown
    ret

; -----------------------------------------------------------------------------
; cp_larrows - the list's two arrows, each greyed at its own end
; in:  DI = content left, BP = content top; gfx lock held
; out: nothing (all registers preserved; leaves [gfx_color] = CBLACK)
;
; The Drivers page's cell (SPEC.md 31.1.1): cp_drv_arrfill's interior, a
; frame and cp_drv_tri's triangle, in a CP_DSW-wide cell so the triangle
; centres. No pressed look: the list acts on the PRESS, as its rows do.
; -----------------------------------------------------------------------------
cp_larrows:
    push ax
    xor al, al
    call cp_larrow
    inc al
    call cp_larrow
    pop ax
    jmp cp_black

cp_larrow:
    call kentm_si                ; KENT: push ax..si
    call cp_larrowok            ; CF = the pen's argument...
    pushf                       ; ...spent below by the direction test
    xor si, si                  ; CP_TRI_UP
    or al, al                   ; the direction BEFORE AX is the cell's x
    mov ax, CP_LAX0
    jz .have                    ; (a mov writes no flags)
    mov si, CP_TRI_DN
    mov ax, CP_LAX1
.have:
    add ax, di
    mov cx, ax
    add cx, CP_DSW - 1
    lea bx, [bp+CP_LAY]
    lea dx, [bx+CP_LAH - 1]
%ifdef KERN_BIG
    mov byte [cp_darr_dn], 0    ; never drawn held (see above)
%endif
    popf
    call cp_arrcell
    call cp_penlive
    jmp kretm_si
%else
    push dx
    sub dx, CP_I0Y
    jl .miss                    ; signed: above the first row
    xor al, al
.scan:
    cmp dx, CP_IROWH
    jl .hit
    sub dx, CP_IROWH
    inc al
    push bx
    mov bl, al
    call cp_nitems              ; the static rows PLUS whatever a loaded
    cmp bl, al                  ; driver publishes (SPEC.md 31.9)
    mov al, bl
    pop bx
    jb .scan
.miss:
    stc                         ; below the last row: no item
    jmp .done
.hit:
    clc
.done:
    pop dx
%endif
    ret

; -----------------------------------------------------------------------------
; cp_listrow - ONE row of the left pane: its bar and its name, ground and all
;
; in:  AL = the visible ORDINAL, DI = content left, BP = content top;
;      caller holds the gfx lock
; out: nothing (all registers preserved; leaves [gfx_color] = CBLACK or CWHITE)
;
; NOTHING IS BLANKED HERE, which is the whole point (SPEC.md 13.14.6 rule 1).
; The bar rect is drawn EVERY time - in the ink when this row is the selection
; and in the GROUND when it is not - so a row that has just lost the bar
; erases it by drawing its replacement, in one write, rather than by having
; the pane wiped out from under it. The name is an OPAQUE font_run, so it
; carries its own paper in the pass that carries the glyph and needs no ground
; laid for it either.
;
; That is what lets a selection MOVE cost two rows instead of a pane: the
; ordinal it left and the ordinal it arrived at, and nothing else on the
; screen changed.
; -----------------------------------------------------------------------------
cp_listrow:
    call kentm_si                ; KENT: push ax..si

    mov bl, al                  ; BL = the ordinal, wanted after the multiply
%ifdef DOCK_OPT
    call cp_lrow                ; AL = the ROW it is on (SPEC.md 31.1.5)...
    jc .skip                    ; ...if it is on the screen at all
%endif
    mov cl, CP_IROWH
    mul cl                      ; AX = ordinal * pitch (8086: mul r/m8)
    add ax, bp
    add ax, CP_I0Y
    mov si, ax                  ; SI = this row's top, and it has to be SI:
                                ; cw_gfx_fill's four arguments are AX, BX, CX
                                ; and DX, DI is the content left and BP the
                                ; content top, so SI is the only register a
                                ; position can sit in across the call

    mov al, bl
    call cp_v2r                 ; AL = the RECORD this ordinal names
    mov bh, al
    mov ax, (CWHITE << 8) | CBLACK  ; --- not selected: the bar rect in the
    cmp bh, [cp_sel]                ; GROUND (AH), which is what takes a bar
    jne .ns                         ; off a row that used to have one - one
    xchg al, ah                     ; write; selected: black bar, white name
.ns:
    mov [gfx_color], ah             ; (`mov` leaves the compare's flags)
    je .bar
    cmp byte [cp_lfull], 0          ; ...unless cp_list laid that ground a
    jne .name                       ; moment ago, and this would be the second
.bar:                               ; write of every white pixel in the rect
    push ax                     ; the text pair, and the record in BH: both
    push bx                     ; live in registers cw_gfx_fill takes as
                                ; arguments. On the STACK rather than in a
                                ; byte of .text, which is what [cp_ipap] was
    lea ax, [di+CP_IBX1]
    lea cx, [di+CP_IBX2]
    mov bx, si
    lea dx, [si+CP_IBH - 1]
    call cp_fill
    pop bx
    pop ax
.name:
    lea cx, [di+CP_IX]          ; --- the name, OPAQUE, on the paper the bar
                                ; just laid (SPEC.md 6.1): font_run carries
    lea dx, [si+CP_ITDY]        ; both in one pass, so there is no ground for
                                ; anything else to lay and no interval in
    push ax                     ; which the row is blank
    mov al, bh
    call cp_item_name           ; SI -> it, static or staged (SPEC.md 31.9).
    pop ax                      ; It clobbers SI and nothing else, which is
    call KERNEL_SEG:cw_font_run ; why the row top could live there until now
%ifdef DOCK_OPT
.skip:
%endif
    jmp kretm_si

; -----------------------------------------------------------------------------
; cp_list - draw the left pane: every item name, the selected one barred
;
; in:  DI = content left, BP = content top; caller holds the gfx lock
; out: nothing
; clobbers: nothing (flags only; leaves [gfx_color] = CBLACK or CWHITE)
;
; THIS IS THE WHOLE-PANE PAINT and it is no longer the redraw path for a
; selection: the pane erase below is the left pane's own GROUND - cp_paint
; does not fill the content, it calls the three routines that each own a pane -
; and it is legitimate exactly once, when the whole thing is being drawn.
; A selection that MOVES calls cp_listrow twice instead (SPEC.md 31.1.4), and
; a list whose membership changed - a driver that came up owns a page - calls
; this, because then every row really has moved.
; -----------------------------------------------------------------------------
%ifdef DOCK_OPT
cp_list:
    cmp byte [cs:cp_wide], 0    ; the wide face draws its own (SPEC.md 135.3)
    jne cp_wlist
    call kentm_bp

                                ; the pane's ground, laid once
    mov ax, di
    mov bx, bp
    lea cx, [di+CP_DIVX - 1]
    lea dx, [bp+CP_CH - 1]
    call cp_wfill

    call cp_lfix                ; the scroll inside the list (SPEC.md 31.1.5)
    call cp_lvis                ; AL = rows shown, CF = it scrolls
    pushf
    mov cl, al
    xor ch, ch                  ; CX = how many rows are drawn
    jcxz .arrows
    mov byte [cp_lfull], 1      ; ...each on the ground laid above, so no
    mov bl, [cp_ltop]           ; BL = the ORDINAL being drawn
.row:
    mov al, bl
    call cp_listrow
    inc bl
    loop .row
    mov byte [cp_lfull], 0      ; row is written twice (SPEC.md 31.1.4)
.arrows:
    popf
    jnc .out
    call cp_larrows             ; ...and the arrows, when it scrolls
.out:
    jmp kretm_bp
%else
cp_list:
    call kentm_bp

                                ; the pane's ground, laid once
    mov ax, di
    mov bx, bp
    lea cx, [di+CP_DIVX - 1]
    lea dx, [bp+CP_CH - 1]
    call cp_wfill

    call cp_nitems
    mov cx, ax
    and cx, 0x00FF              ; CX = how many rows there are
    jcxz .out
    mov byte [cp_lfull], 1      ; ...each on the ground laid above, so no
    xor bx, bx                  ; BL = the ORDINAL being drawn
.row:
    mov al, bl
    call cp_listrow
    inc bl
    loop .row
    mov byte [cp_lfull], 0      ; row is written twice (SPEC.md 31.1.4)
.out:
    jmp kretm_bp
%endif

; -----------------------------------------------------------------------------
; cp_divider - the 1px rule between the two panes
;
; in:  DI = content left, BP = content top; caller holds the gfx lock
; out: nothing
; clobbers: nothing (flags only; leaves [gfx_color] = CBLACK)
; -----------------------------------------------------------------------------
cp_divider:
    call kentm_si               ; the line cell clobbers AX..DX (SPEC.md 5.7.3)
    call cp_black
    lea ax, [di+CP_DIVX]
    mov bx, bp
    lea dx, [bp+CP_CH - 1]
    call KERNEL_SEG:apic_gfx_vline            ; in AX = x, BX = y1, DX = y2
    jmp kretm_si                ; (-3, vsp1)

; -----------------------------------------------------------------------------
; cp_promise - the panel's content stands still unless the CLOCK is on it
; in:  nothing; the gfx lock HELD by the caller (cp_page's contract)
; out: nothing (every register and the flags preserved)
;
; SPEC.md 31.12, which is SPEC.md 11.96.1's promise answered per PAGE.
;
; The panel has NO WORKER, and on every page but one nothing in it changes
; without a click - which cannot reach a window that is not frontmost, and a
; frontmost window never holds a cache (11.96.4 drops it). The exception is
; Date & Time: ui_task calls cp_tick once a second, and cp_tick_x SKIPS
; DRAWING when wm_obscured says so. That is 11.96.1's disqualifier exactly -
; the clock advances and the glass does not - so a cache taken before it
; shows the wrong time on the raise.
;
; So the promise is [cp_sel] != CP_ITIME. No depth claim goes with it: the
; panel's content is 22,190 bytes at four planes and already fits under
; wm_su_kb's ceiling, and it draws in CDGRAY (SPEC.md 47), so a two-colour
; claim would be a lie for nothing.
; -----------------------------------------------------------------------------
;
; cp_unpromise - WITHDRAW, whatever the page: the wallpaper door (SPEC.md
; 136.12.4) changes the Wallpaper page's preview and live row from ANOTHER
; program's callback, while that program's window covers the panel - the
; second disqualifier of SPEC.md 31.12. The withdrawal drops the cache, so
; cp_repost's repaint is W_PAINT's; the next cp_page promises again.
; Same contract as cp_promise (every register and the flags preserved)
%ifdef OS88_WALL
cp_unpromise:
    pushf
    push ax
    jmp short cp_promise.no
%endif
cp_promise:
    pushf
    push ax
%ifdef OS88_WALL
    mov ah, 1                           ; AH = the answer, 1 = promise
    cmp byte [cp_sel], CP_ITIME
    jne .find
%ifdef KERN_BIG
    cmp byte [cs:cp_wide], 0            ; ...but the WIDE face banks only its
    jne .find                           ; chrome, and the clock is in the body
%endif                                  ; it repaints (SPEC.md 135.3.2)
.no:
    mov ah, 0                           ; the clock is on the pane: withdraw,
.find:                                  ; and wm_flag drops the claim with it
%endif
    push bx
    push di
    mov al, KIND_CTRL
    KDOOR inst_find_kind                ; CF = 1: no live panel, nothing to
    jc .out                             ; promise about - cp_page runs from
                                        ; the paint, and the record is what
                                        ; carries the flag. AH survives it
    mov bx, [di+I_WIN]
%ifdef OS88_WALL
    mov al, ah
    mov ah, WFB_SAVEU
%else                                   ; (kern_small: no door, and the
    mov ax, WFB_SAVEU * 256 + 1         ; image stays byte for byte)
    cmp byte [cp_sel], CP_ITIME
    jne .say
    xor al, al                          ; the clock is on the pane: withdraw,
.say:                                   ; and wm_flag drops the claim with it
%endif
    KDOOR wm_flag                       ; the CELL (OSAPI_WM_FLAG): the Control
                                        ; Panel answers SPEC.md 11.96.1's
                                        ; promise per PAGE, from its
                                        ; module (SPEC.md 31.12)
.out:
    pop di
    pop bx
    pop ax
    popf
    ret

; -----------------------------------------------------------------------------
; cp_page - draw the right pane: the selected item's page
;
; in:  DI = content left, BP = content top; caller holds the gfx lock
; out: nothing
; clobbers: nothing (flags only; [gfx_color] is left wherever the page ended)
; Erases the pane, then dispatches through the item record with DI moved to
; the pane's left edge (the pane top is the content top). Like cp_list, the
; erase is what makes this the redraw path when the selection moves.
; -----------------------------------------------------------------------------
cp_page:
    call cp_promise             ; ...and WHICH page it is decides whether this
                                ; window's content stands still (SPEC.md
                                ; 31.12). Here because every path that
                                ; changes the answer - the click, the paint,
                                ; and cp_open's first draw - goes through this
                                ; one routine
    push ax
    push bx
    push cx
    push dx
    push si
    push di

%ifdef KERN_BIG
    call cp_dwide               ; a WIDE driver page lays its own ground over
    jc .lay                     ; the whole page area (SPEC.md 135.3.1)
%endif
                                ; erase the pane, divider column excluded
    lea ax, [di+CP_DIVX + 1]
    mov bx, bp
    lea cx, [di+CP_CW - 1]
    lea dx, [bp+CP_CH - 1]
    call cp_wfill
.lay:
    add di, CP_RX               ; DI = pane left, BP = pane top
    call cp_item_paint

    jmp kretm_di

; =============================================================================
; Item 0: the Scheduler page
; =============================================================================

; -----------------------------------------------------------------------------
; cp_sched_paint - paint the Scheduler page (stateless)
;
; in:  DI = pane left, BP = pane top (pane already white-filled, lock held)
; out: nothing
; clobbers: nothing (flags only; leaves [gfx_color] = CBLACK)
; The heading, the two radio labels and the caption in black, then both
; radio glyphs with the live mode's one filled (SPEC.md 31.1).
; -----------------------------------------------------------------------------
cp_sched_paint:


    call cp_lbl                 ; row 0 label
    dw cp_s_pre, CP_PLX, CP_PR0Y + CP_PLDY

    call cp_lbl                 ; row 1 label
    dw cp_s_coop, CP_PLX, CP_PR0Y + CP_PROWH + CP_PLDY

    call cp_lbl                 ; caption: the flip is immediate
    dw cp_s_cap, CP_PMX, CP_PCAPY

    jmp cp_radios              ; both glyphs, filled per the live mode


; -----------------------------------------------------------------------------
; cp_run - one Control Panel label, OPAQUE (SPEC.md 31.11)
; in:  SI -> ASCIIZ, CX = x, DX = y, [gfx_color] = the ink; gfx lock held
; out: nothing (all registers preserved)
;
; Every page here letters onto the pane `cp_page` has just white-filled, so
; the background is a constant and the ink is whatever pen the caller set -
; including CDGRAY with [gfx_dis], which SPEC.md 6.1.12 now folds into the
; run's own mask instead of sending it back to the pair.
;
; Reading the pen rather than taking it in AL is what made this a mechanical
; change: twenty-six call sites already set [gfx_color] and then called
; cw_font_str, and every one of them became this without touching the line
; above it. It is also SHORTER - a near call in this segment against a far
; call to the shim - so the conversion took .text off rather than adding it.
;
; DEFINED OUTSIDE EVERY %ifdef, and it landed inside OS88_THEME's first: the
; theme is on in the default build and off in kern_small, so `make` was clean
; and `make small` could not find the symbol at twenty-six sites. That is
; SPEC.md 62.9.15's whole point, and test-full's buildmatrix row is what said
; so before a release did.
; -----------------------------------------------------------------------------
; -----------------------------------------------------------------------------
; cp_gemit / cp_bemit - draw one control, unless [cp_only] named another
; in:  as os88ui_glyph_f / os88ui_btn_f, with cp_dngly / cp_dnbtn already run
; out: nothing (all registers preserved)
;
; Every control on every page goes through cp_dngly or cp_dnbtn to pick up its
; pressed look, and those are the only two routines that know a control's id -
; so they are where the filter belongs, and these two are where it is spent.
; SPEC.md 31.1.3 is the reason there is a filter at all: a press edge used to
; redraw the page's WHOLE control set, and a 12x12 glyph is 82.8 ms of the
; field machine's time for the Sound page's three.
;
; The skip is consumed rather than tested, so it cannot leak: cp_vid_rows draws
; a glyph with no down state and no cp_dngly before it, and would otherwise
; inherit whatever the last control armed.
;
; cp_chk / cp_gnz / cp_rad / cp_gz - ONE GLYPH ROW in a call (CTRL.DRV size
; pass 1): the set bit decided by the flags the caller left, then cp_dngly
; (kern_big) and cp_gemit, which is what every row of every page spelled out
; in nine instructions. cp_rad is a radio and cp_chk a check box; cp_gz and
; cp_gnz take AX (AH = OS88UI_DIS or 0) already loaded. The radios are set on
; ZF and the check boxes on NZ, because that is how each one's state reads:
; a radio is "this row IS the value", a box is "this byte is not zero".
; in:  CX, DX = the glyph's top-left, BH = its control id (kern_big), flags
; -----------------------------------------------------------------------------
cp_chk:
    mov ax, OS88UI_GCHECK       ; (a `mov` writes no flags)
cp_gnz:
    jz cp_gdraw
    jmp short cp_gon
cp_rad:
    mov ax, OS88UI_GRADIO
cp_gz:
    jnz cp_gdraw
cp_gon:
    or al, OS88UI_GON
cp_gdraw:
%ifdef KERN_BIG
    call cp_dngly
%endif
cp_gemit:
%ifdef KERN_BIG
    shr byte [cp_skip], 1       ; ...one-shot: [cp_skip] is 0 or 1 (cp_skipset),
    jc .out                     ; so this clears it and CF is the skip (driver
%endif                          ; size pass 2: -6 a site, and faster)
    CPXN os88ui_glyph           ; IN THIS IMAGE (OS88UI_KGLYPH, fdlg.inc)
%ifdef KERN_BIG
.out:
%endif
    ret

cp_bemit:
%ifdef KERN_BIG
    shr byte [cp_skip], 1       ; (cp_gemit's)
    jc .out
%endif
%ifdef KERN_SMALL
    call os88ui_kbtn            ; this image's own (fdlg.inc, OS88UI_KBTNIMG)
%else
    CPXC os88ui_kbtn            ; (os88ui_btn_f went: kernel size pass 15)
%endif
%ifdef KERN_BIG
.out:
%endif
    ret

; The image's NEAR doors to six far routines it calls often enough that a
; five-byte far call at every site costs more than one of these: 38 sites at
; 2 bytes each against 36 bytes here (kernel size pass 8). Each is the far
; call and a ret, so registers and flags come back exactly as the callee left
; them; the price is a near call and ret, ~11 us against a primitive's ~756.
; cp_krect - THE kernel's one button rect (SPEC.md 20.5.1), pane-relative in:
; AX, DX = left, top and CX, BX = right, bottom, all offsets from DI, BP.
; out: BX = os88ui_krect, filled; AX, CX, DX clobbered. Every caller of it is
; the UI task under the gfx lock, so one rect is enough and a second is .bss
; nobody needs. Four buttons spelt the eight-instruction fill out each
; (CTRL.DRV size pass 1)
;
; CPKRECT l, t, r, b - the four immediates and the call, as one site: on
; kern_big `call cp_krecti` and the four words after it (11 bytes for 15),
; which cp_krecti reads and steps the return past. Six sites there pay its 20
; bytes and four more; kern_small's two spell it out (kern_mega size pass 3)
%ifdef KERN_BIG
; CPBTN l, t, r, b, label, id - a WHOLE button painter whose rect and label
; are constants: `call cp_btni` and eleven bytes after it, for the
; kentm_bp / CPKRECT / CPSTAGE / `mov al, id` / `jmp cp_btfill` that five
; painters spelt out (25 bytes each). It is the painter's LAST instruction:
; cp_btni never returns to it - it pops the address of the fields, banks
; the painter's caller's registers and ends in cp_btfill's kretm_bp, which
; returns to that caller - with BX = the fields' address, not the caller's
; (cp_ctlgroup banks it). Same registers into cp_btfill as the spelt-out
; form: BX = os88ui_krect, SI = the staged label, AL = the id (AH is
; nobody's: os88ui_kbtn's kernel arm takes BX, SI and DI)
; It sits ABOVE cp_krecti on purpose: cp_krectb FALLS INTO cp_krect, and
; when this body sat between them every CPKRECT site - and cp_btni's own
; `call cp_krectb` - ran on into cp_btni, which recursed eight words a level
; until the UI task's canary died (the Drivers, Sound, Theme and Wallpaper
; pages; cp_krect's guard below now fails the build instead)
%macro CPBTN 6
    call cp_btni
    dw %1, %2, %3, %4, %5
    db %6
%endmacro
cp_btni:
    ; STKBALANCE-OK: the call is the painter's tail - this pops its return (the fields' address) and kretm_bp returns to the painter's caller
    pop bx                      ; BX -> l, t, r, b, the label, the id
    call kentm_bp
    push word [cs:bx+10]        ; the id, past the krect below
    mov si, [cs:bx+8]
    call cp_stage               ; SI = the label, staged (BX kept)
    call cp_krectb              ; BX = os88ui_krect
    pop ax                      ; AL = the id
    jmp cp_btfill
%macro CPKRECT 4
    call cp_krecti
    dw %1, %2, %3, %4
%endmacro
cp_krecti:
    pop bx                      ; BX -> the four words
    lea ax, [bx+8]
    push ax                     ; ...and the real return is past them
cp_krectb:                      ; (cp_btni's entry: BX -> the words already)
    mov ax, [cs:bx]
    mov dx, [cs:bx+2]
    mov cx, [cs:bx+4]
    mov bx, [cs:bx+6]           ; ...and FALLS INTO cp_krect
cp_krectb_end:

%else
%macro CPKRECT 4
    mov ax, %1
    mov dx, %2
    mov cx, %3
    mov bx, %4
    call cp_krect
%endmacro
%endif
cp_krect:
%ifdef KERN_BIG
%if cp_krect - cp_krectb_end != 0
  %error "ctrl: cp_krectb falls into cp_krect, so nothing may sit between them"
%endif
%endif
    add ax, di
    mov [os88ui_krect+0], ax
    add dx, bp
    mov [os88ui_krect+2], dx
    add cx, di
    mov [os88ui_krect+4], cx
    add bx, bp
    mov [os88ui_krect+6], bx
    mov bx, os88ui_krect
    ret

; --- cp_kgo / cp_cgo - CPXK's and CPXC's far hop, built by hand (kernel.asm's
; KGO_PAIR, which says how; `.boot3` carries the same pair as b3_kgo /
; b3_cgo for drv_boot_x's cone and the boot's copies of the adapter switch -
; BOOT3-PLAN waves 2 and 4; the blob's bvs_kgo/bvs_cgo went in wave 4)
KGO_PAIR cp
%ifdef KERN_BIG
EXF_SYNC cxf, CPXC              ; the arrangement row's EXTD.DRV sync (extmod.inc)
%endif

cp_wfill:   mov byte [gfx_color], CWHITE ; ...a fill in the GROUND, which is
                                    ; what six sites set the pen for first
cp_fill:    call KERNEL_SEG:cw_gfx_fill
            ret
cp_penlive: CPXK gfx_pen_live
            ret
%ifdef OS88_DRIVERS
cp_drvrow:  CPXC drv_row_x      ; (the resident far shim went, size pass 14)
%else
cp_drvrow:  call COLD_SEG:drvf_drv_row  ; kern_small: driver.inc's refusing stub
%endif
            ret
cp_clssvc:  call COLD_SEG:drvf_drv_cls_svc
            ret
cp_pencf:   call KERNEL_SEG:cw_gfx_pen_cf
            ret

; cp_repost - a setting that changes the WORLD: remembered on close (SPEC.md
; 31.8), every window repainted by ui_task (SPEC.md 13) and said once (13.13).
; [cp_dirty] and [cp_wdirty] are adjacent, so one word store sets both.
; clobbers: nothing
cp_repost:
    mov word [cp_dirty], 0x0101
    inc byte [ui_post]          ; zero/non-zero, and swept every tick
    ret

; cp_lbl - stage an image string and letter it at a PANE-relative spot: the
; three words after the call are {string, x, y}, and it returns past them.
; out: SI = cp_sbuf, CX/DX absolute - exactly CPSTAGE + cp_runp's state
; Ten labels spelled CPSTAGE / mov cx / mov dx / call cp_runp; this is nine
; bytes a site against fifteen (kernel size pass 8).
cp_brun:                        ; cp_run in BLACK: the pen first, as a dozen
    call cp_black               ; sites spelt it
    jmp short cp_run
; cp_black / cp_wdset - the two five-byte stores this image made most often,
; as near doors: three bytes a site against five. Neither writes a flag.
cp_black:   mov byte [gfx_color], CBLACK
            ret
cp_wdset:   mov byte [cp_wdirty], 1     ; remembered on close (SPEC.md 31.8)
            ret
cp_blbl:                        ; ...in BLACK: four labels set the pen first
    call cp_black
cp_lbl:
    pop si                      ; SI -> the record, in the image
    add si, 6
    push si                     ; ...and the real return is past it
    mov cx, [cs:si-4]
    mov dx, [cs:si-2]
    mov si, [cs:si-6]
    call cp_stage               ; ...and FALLS INTO cp_runp, below

; cp_runp - cp_run at PANE-relative CX/DX: DI/BP are added first, so a caller
; names its row's offsets with two plain immediates. Falls into cp_run.
; out: CX/DX absolute, as cp_run's callers had them
cp_runp:
    add cx, di
    add dx, bp
cp_run:
    push ax
    mov al, [gfx_color]
    mov ah, CWHITE              ; the pane, and it is NOT themed (see
    call KERNEL_SEG:cw_font_run ; cp_thm_paint): content, in the ordinary pens
    pop ax
    ret

%ifdef OS88_THEME
; -----------------------------------------------------------------------------
; cp_thm_paint - the Theme page (SPEC.md 76.4)
; in:  DI = pane left, BP = pane top; gfx lock held
; out: nothing (all registers preserved)
;
; TWO groups: the theme, and SPEC.md 11.99's zoom. They share a page because
; they are the same question asked twice - what the machine spends on looking
; like itself - and the zoom is the one that costs TIME rather than pixels:
; ~137 ms of held gfx lock per window appearing, leaving or minimizing.
; -----------------------------------------------------------------------------
cp_thm_paint:

    call cp_lbl                 ; theme row 0
    dw cp_s_tbrt, CP_PLX, CPH_R0Y + CP_PLDY
    call cp_lbl                 ; theme row 1
    dw cp_s_tdrk, CP_PLX, CPH_R1Y + CP_PLDY
%ifdef KERN_BIG
    call cp_thm_colgrey         ; theme row 2 - drawn on every adapter, and
    call cp_pencf               ; GREYED where the machine has no colour
                                ; (SPEC.md 47 rule 3, 76.12.1): the pen AND
                                ; [gfx_dis] together, which on a 1bpp adapter
                                ; is the whole difference (SPEC.md 47 rule 1)
    call cp_lbl
    dw cp_s_tclr, CP_PLX, CPH_R2Y + CP_PLDY
    call cp_penlive
    call cp_lbl                 ; theme row 3 - never greyed: whether
    dw cp_s_twin, CP_PLX, CPH_R3Y + CP_PLDY ; WIN95.DRV reads is the click's
%endif                          ; to find out (SPEC.md 76.14.10)

%ifdef WM_ANIM
    call cp_lbl                 ; --- the second group's heading
    dw cp_s_tanim, CP_PMX, CPH_H2Y
    call cp_lbl                 ; anim row 0
    dw cp_s_ton, CP_PLX, CPH_A0Y + CP_PLDY
    call cp_lbl                 ; anim row 1
    dw cp_s_toff, CP_PLX, CPH_A1Y + CP_PLDY
%endif


%ifdef KERN_BIG
    jmp cp_thm_ctls             ; the radios and the Screen Saver button
%else                           ; (SPEC.md 79.7)
    jmp cp_thm_radios
%endif

%ifdef KERN_BIG
; -----------------------------------------------------------------------------
; cp_thm_btn - the Screen Saver button (SPEC.md 79.7)
; in:  DI = pane left, BP = pane top; gfx lock held
; out: nothing (all registers preserved)
;
; OS88UI_FILL, because a RELEASE redraws this button over a PRESSED one and
; nothing else erases it; on a full page paint cp_page has already whited the
; pane, so the fill is over white and costs one gfx_fill either way.
;
; IT DOES NOT GREY (SPEC.md 47 rule 3). Whether SAVER.DRV can be read is not a
; fact anybody holds - it is a mount, a directory search and a heap claim, and
; the only honest test is doing the thing. The press does it and says so with
; the toast the panel's own load refusal already uses.
; -----------------------------------------------------------------------------
cp_thm_btn:                     ; ...pressed if it is the one down (13.8.3)
    CPBTN CPH_BTX, CPH_BTY, CPH_BTX + CPH_BTW - 1, CPH_BTY + CPH_BTH - 1, cp_s_tsave, CPH_CSAVE

; -----------------------------------------------------------------------------
; cp_thm_cust_btn - the Customize... button, beside the Color row (SPEC.md
; 76.14)
; in:  DI = pane left, BP = pane top; gfx lock held
; out: nothing (all registers preserved)
;
; GREYS where Color itself greys (SPEC.md 47 rule 1): cp_thm_colgrey is the
; one predicate behind the Color label, the Color radio's refusal AND this
; button, so the three cannot disagree. Unlike the Screen Saver button above,
; this one CAN grey on a fact (rule 3): whether the primary adapter has
; colour in it is known before the click, not discovered by making it.
;
; IT DOES NOT GREY ON THE THEME RADIO. It did - live only while Color or
; Windows was - and on VGA a greyed button is dark-grey letters in a BLACK
; frame, so under Bright it looked live and every click on it was silently
; refused. Nothing needed the rule: THMPAL.DRV banks the kind it was opened
; over, every change it makes is a Color, and Cancel puts Bright or Dark back.
; -----------------------------------------------------------------------------
cp_thm_cust_btn:
    call kentm_bp
    CPKRECT CPH_CZX, CPH_CZY, CPH_CZX + CPH_CZW - 1, CPH_CZY + CPH_CZH - 1 ; BX = os88ui_krect
    CPSTAGE cp_s_tcust
    call cp_thm_colgrey         ; the FACT, not the radio above it: see below
    mov di, OS88UI_FILL         ; (a `mov` keeps CF)...
    adc di, 0                   ; ...| OS88UI_DIS (1) when greyed
    mov al, CPH_CCUST
    call cp_dnbtn               ; ...pressed if it is the one down (13.8.3)
    call cp_bemit
    jmp kretm_bp
%endif

%ifdef KERN_BIG
; -----------------------------------------------------------------------------
; cp_thmv_open - load THMPAL.DRV and ask it to open the Customize window
;                (SPEC.md 76.14.14)
; in:  the gfx lock is HELD - a Control Panel click (SPEC.md 31.1)
; out: CF = 0 the window is up; CF = 1 not, [thmv_row+DRVR_ERR] says why
;
; HERE IN THE PANEL'S IMAGE, NOT IN .cold: the button that calls it is this
; image's, so the loader costs the kernel nothing. What stays resident is the
; row (kernel/driver.inc), drv_call's range test and the reap that every panel
; close runs (drv_cp_closed_x's tail). The window is handed the three addresses it edits -
; the Color row, the struct's 'TP' record and [thm_cstrp] - so it needs no
; symbol and the kernel needs no preset table and no call to set one.
%ifdef KERN_BIG
; -----------------------------------------------------------------------------
; cp_thm_apply - the Theme page's radio (SPEC.md 76.4), and CPG_THMSET's
; in:  AL = a THM_* kind - greying already asked (cp_thm_colgrey)
; out: CF = 1 it was already live and nothing changed; CF = 0 applied, every
;      window owed its repaint and SYSTEM.CFG owed at the close. Keeps AX
; -----------------------------------------------------------------------------
cp_thm_apply:
    cmp al, [thm_kind]
    stc
    je .r                       ; already live: change nothing
    cmp al, THM_COLOR           ; Color and Windows are ONE row and a title
    jb .tstyle                  ; style (SPEC.md 76.14.13): bit 2 of
    and byte [thm_cstrp], 0FBh  ; [thm_cstrp] is what thm_set promotes Color
    cmp al, THM_WIN             ; to Windows on, so the radio that names
    jne .tstyle                 ; plain Color clears it and the Windows radio
    or byte [thm_cstrp], 4      ; sets it - the page and Customize's style
.tstyle:                        ; group then cannot disagree
    call COLD_SEG:thm_set
    jnc .tok                    ; WIN95.DRV could not be mounted (SPEC.md
    push si                     ; 76.14.1): thm_set has adopted the nearest
    mov si, cp_s_tnowin         ; theme that needs no module and [thm_kind]
    call sc_m_say               ; says which - the radios read it back, and
    pop si                      ; the toast says why they did not move. The
.tok:                           ; line is in THIS image, so sc_m_say (ES = CS)
    call cp_repost              ; ...remembered on close (SPEC.md 31.8)
    clc
.r:
    ret

; cp_thm_pre - CPG_THMPRE (SPEC.md 135.11): CPWIDE.DRV has just put a preset's
; row over the Color row and its number into 'TP'; apply Color, which
; thm_set promotes to Windows when [thm_cstrp]'s bit 2 says so. cp_thm_apply
; without its "already live" answer - a second preset is a change
cp_thm_pre:
    mov al, THM_COLOR
    jmp short cp_thm_apply.tstyle

; -----------------------------------------------------------------------------
; cp_thm_saver / cp_thm_cust - open the screen saver's settings (SPEC.md 79.7)
; or Customize... (THMPAL.DRV, SPEC.md 76.14.14): the overlay, then its
; window, and when there is none the reason said out loud - the LOADER's own
; words (drv_errstg) for a load that failed, the beep for a window table that
; was full (DRVE_OK: not about the disk, so it does not say the disk). The
; page's two buttons and CPG_SAVER / CPG_THMCUST (SPEC.md 135.4) alike
; in:  nothing. out: nothing; every register kept
; -----------------------------------------------------------------------------
cp_thm_saver:
    push ax
    push bx
    mov al, SSV_CFG
    CPXC ss_open                ; ssf_cfg's two instructions, from here
    mov bx, ss_row
    jmp short cp_thm_said
cp_thm_cust:
    push ax
    push bx
    call cp_thmv_open
    mov bx, thmv_row
cp_thm_said:                    ; CF = the open's refusal, BX = its row
    jnc .ok
    mov al, [bx+DRVR_ERR]
    or al, al
    jz .beep
    cmp al, DRVE_NERR
    jae .beep                   ; out of range: the beep, never silence
    push si
    call drv_errstg
    call cp_toast
    pop si
    jmp short .ok
.beep:
    KDOOR snd_beep
.ok:
    pop bx
    pop ax
    ret
%endif

; -----------------------------------------------------------------------------
cp_thmv_open:
    call kentm_bp               ; KENT: push ax..bp (AX too: the caller reads
    mov bx, thmv_row            ; [thmv_row+DRVR_ERR] for itself afterwards)
    CPSTAGE cp_thmv_fname       ; THE FILE NAME IS STAGED, not resident (kernel
    mov [bx+DRVR_FILE], si      ; size pass 13): drv_load_at reads it through
                                ; DS, and this is the one code that loads the
                                ; row, so the name lives in this image and
                                ; cp_sbuf carries it for the length of the
                                ; call. Nothing else reads thmv_row's FILE or
                                ; TITLE - it is past DRV_MAX, so no walk meets it
    CPXC drv_load_at  ; CF = 0 immediately once it is already live
    jc .no
    push es
    mov es, [bx+DRVR_SEG]
    cmp word [es:10], THMV_ABI_VER
    pop es
    je .ok
    CPXC drv_release  ; never call an incompatible private overlay
    mov byte [bx+DRVR_ERR], DRVE_BAD
    jmp short .no
.ok:
    mov si, THM_CROW
    mov di, drv_cfg + CFG_THMP
    mov dx, thm_cstrp
    mov ch, [thm_kind]
    mov bp, [bx+DRVR_ENT]
    mov al, THMV_OPEN
    CPXC drv_call
    jnc .out
    mov bx, thmv_row            ; it loaded and then refused: give it back -
    mov bp, [bx+DRVR_ENT]       ; the panel close's own two steps (the tail
    mov al, THMV_CLOSE          ; of drv_cp_closed_x), through the two far
    CPXC drv_call               ; entries. The row and the entry are loaded
    CPXC drv_release  ; again: a refusing driver may answer in
.no:                            ; BX, and drv_call spends BP
    stc
.out:
    jmp kretm_bp                ; pops and a ret: CF survives
cp_thmv_fname: db 'THMPAL.DRV', 0   ; staged into cp_sbuf above (ss_fname's
                                ; shape, one image along: no row on the
                                ; Drivers page and no caption)
%endif

; cp_thm_colpen - the pen for the Color row: greyed unless this machine has
;                 an adapter that can show it (SPEC.md 76.12.1)
; out: CF = 1 when greyed - which is os88ui_glyph's argument too, so ONE
;      predicate drives the label, the glyph and cp_thm_click's refusal
; cp_thm_colgrey - MAY this machine show the Color theme? (internal)
; out: CF = 1 -> the row is greyed and the click refuses; every register kept
;
; SPEC.md 47 rule 1: ONE predicate drives the greying, the glyph and the
; refusal, so the three cannot disagree - and it is a FACT (rule 3), not a
; guess: SPEC.md 39.4 reduces every index outside {0,15} to black, white or
; the 50% dither, so on a 1bpp adapter Color would BE Bright. The test is the
; PRIMARY'S DEPTH - VID_VGA and VID_EGA are the two 4-plane kinds - and it
; must match thm_set's own refusal (SPEC.md 76.12.1). It was `cmp [vid_kind],
; VID_VGA` while VGA was the only colour adapter. It is NOT [vid_mono]: this
; is reached from the page's own paint and click, inside a lock hold in which
; the panel has just drawn on ITS display, and on a two-card desktop that byte
; names the display last drawn on (SPEC.md 39.14.3) - so spelt that way a
; panel dragged onto the Hercules greyed Color, and cancelled the click, on a
; machine whose primary is a VGA. [vid_kind] is the primary's and vid_ctx_act
; never moves it.
;
; IT IS thm_set's OWN ARITHMETIC (vga12.inc), not a list of kinds: kind - 1
; below 2 is HERC or CGA, the 1bpp pair, and every other kind is colour. It
; named VID_VGA and VID_EGA, so when VID_VESA came thm_set took Color on a
; VESA desktop and this row greyed it - the drift rule 1 forbids (SPEC.md
; 76.12.1).
%ifdef KERN_BIG
%if VID_VGA != 0 || VID_HERC != 1 || VID_CGA != 2
  %error "cp_thm_colgrey: kind - 1 < 2 must be exactly the 1bpp kinds, as in thm_set"
%endif
cp_thm_colgrey:
    push ax
    mov al, [vid_kind]
    cmp al, VID_MCGA            ; MCGA is 1bpp (SPEC.md 39.35) and `dec` would
    jne .notmcga                ; take it to 4: folded onto HERC first
    mov al, VID_HERC
.notmcga:
    dec ax                      ; VGA -> FF, HERC -> 0, CGA -> 1, EGA -> 2,
    cmp al, 2                   ; VESA -> 3: CF = 1 on 1bpp, and pop keeps it
    pop ax
    ret

%endif

; -----------------------------------------------------------------------------
; cp_thm_click - a click inside the Theme page
; in:  DI = pane left, BP = pane top, CX = pane-relative x (ignored),
;      DX = pane-relative y; gfx lock held by the caller
; out: nothing (flags only)
;
; cp_sched_click's shape twice over. The x coordinate is ignored, as it is
; there: the bands span the pane, so the glyph and its label both select the
; row. Comparisons are SIGNED - see cp_onclick_x. THE GAP BETWEEN THE GROUPS
; IS DEAD: the Scheduler page can let its two bands touch because a click has
; only one group it could mean, and here a generous band would put "half way
; between Dark and On" into one of them.
; -----------------------------------------------------------------------------
cp_thm_click:
%ifdef KERN_BIG
    cmp cx, CPH_BTX             ; --- the Screen Saver button, claimed only
    jl .groups                  ; INSIDE its rectangle: its rows are the Off
    cmp cx, CPH_BTX + CPH_BTW - 1
    jg .cust                    ; a press outside may be
                                ; Customize on the Color row
    cmp dx, CPH_BTY             ; group's
    jl .cust
    cmp dx, CPH_BTY + CPH_BTH - 1
    jg .groups
    mov al, CPH_CSAVE
    call cp_ctl                 ; ...and it FIRES ON THE RELEASE (SPEC.md
    jc .donej                   ; 13.8.3): opening a window is not a safe
                                ; prefix action, so a mis-aimed press has to
                                ; be cancellable by sliding off
    call cp_thm_saver           ; the overlay, its window, and the reason
                                ; when there is none (below)
.donej:                         ; ...and the five refusals above. NO BANK:
    ret                         ; cp_item_click's is the page's (driver size
                                ; pass 2)

; --- Customize..., beside the Color row (SPEC.md 76.14) --------------------
; Tested here, BEFORE the band logic below that ignores X entirely, because
; this rect sits INSIDE the theme group's own Y band (CPH_B0Y1..CPH_B3Y2): a
; miss on any of the four bounds falls through to .groups exactly as a click
; outside this button, anywhere else on the Color row, already does.
.cust:
    cmp dx, CPH_CZY
    jl .groups
    cmp dx, CPH_CZY + CPH_CZH - 1
    jg .groups
    cmp cx, CPH_CZX
    jl .groups
    cmp cx, CPH_CZX + CPH_CZW - 1
    jg .groups
    call cp_thm_colgrey         ; greyed is inert on the release too, through
    jc .donej                   ; the predicate that greyed it
    mov al, CPH_CCUST
    call cp_ctl                  ; ...and it FIRES ON THE RELEASE (13.8.3),
    jc .donej                    ; ssf_cfg's own reason: opening a window is
                                  ; not a safe prefix action
    jmp cp_thm_cust              ; the overlay, its window, or why not
.groups:
%endif
    cmp dx, CPH_B0Y1
    jl .done
%ifdef KERN_BIG
    cmp dx, CPH_B3Y2
%else
    cmp dx, CPH_B1Y2            ; no Color row on this build (SPEC.md 76.12.3)
%endif
    jg .anim                    ; below the theme group: try the other one

    mov al, THM_DARK
    cmp dx, CPH_B0Y2
    jle .tbright
%ifdef KERN_BIG
    cmp dx, CPH_B1Y2
    jle .tset
    mov al, THM_WIN             ; ...the fourth, Windows (SPEC.md 76.14.10)
    cmp dx, CPH_B2Y2
    jg .tset
    mov al, THM_COLOR           ; ...and the third refuses where it is greyed,
    call cp_thm_colgrey         ; through the predicate that greyed it
    jc .done
%endif
    jmp short .tset
.tbright:
    mov al, THM_BRIGHT
.tset:
%ifdef KERN_BIG
    call cp_ctli                ; ...and it IS the control: id 1 to 4
    jc .done                    ; (SPEC.md 13.8.3)
%endif
%ifdef KERN_BIG
    call cp_thm_apply           ; (below: CF = 1 already live)
    jc .done
%else
    cmp al, [thm_kind]
    je .done                    ; already live: change nothing
    call COLD_SEG:thm_set
    call cp_repost              ; remembered on close (SPEC.md 31.8)
%endif
    jmp cp_thm_radios

.anim:
%ifndef WM_ANIM
    ret                         ; no zoom in this build: the rows are drawn
%else                           ; greyed and refuse, which is SPEC.md 47's
    cmp dx, CPH_A0Y1            ; predicate shared by the greying and the
    jl .done                    ; refusal rather than two opinions
    cmp dx, CPH_A1Y2
    jg .done

    xor al, al                  ; --- lower band = Off
    cmp dx, CPH_A0Y2
    jg .aset
    inc al                      ; upper band = On
.aset:
    mov ah, al
%ifdef KERN_BIG
    add al, 5                   ; ...id 5 or 6 (SPEC.md 13.8.3)
    call cp_ctl
    jc .done
    mov al, ah
%endif
    cmp al, [wm_animon]
    je .done                    ; already live
    mov [wm_animon], al
    call cp_wdset               ; remembered on close - and NOTHING else is
    call cp_thm_radios          ; owed: the zoom is not on screen, so there is
%endif                          ; nothing to repaint and no [cp_dirty]
.done:
    ret

; -----------------------------------------------------------------------------
; cp_thm_radios - all four theme glyphs, each group's live row filled
; -----------------------------------------------------------------------------
cp_thm_radios:
    call kentm_si                ; KENT: push ax..si

    lea cx, [di+CP_PGX]         ; CX = glyph left x (every row)

    mov bl, [thm_kind]          ; --- the theme group
    lea dx, [bp+CPH_R0Y]        ; row 0: Bright
%ifdef KERN_BIG
    mov bh, 1
%endif
    or bl, bl
    call cp_rad
    lea dx, [bp+CPH_R1Y]        ; row 1: Dark
%ifdef KERN_BIG
    mov bh, 2
%endif
    cmp bl, THM_DARK
    call cp_rad
%ifdef KERN_BIG
    lea dx, [bp+CPH_R2Y]        ; row 2: Color, greyed off a colour adapter
    call cp_thm_colgrey         ; CF = greyed...
    mov ax, OS88UI_GRADIO
    adc ah, 0                   ; ...is AH = OS88UI_DIS (1) or 0
    mov bh, 3
    cmp bl, THM_COLOR
    call cp_gz
    lea dx, [bp+CPH_R3Y]        ; row 3: Windows (SPEC.md 76.14.10)
    mov bh, 4
    cmp bl, THM_WIN
    call cp_rad
%endif

%ifdef WM_ANIM
    mov bl, [wm_animon]         ; --- the animation group
    lea dx, [bp+CPH_A0Y]        ; row 0: On
    mov bh, 6                   ; ...id 6, which is what cp_thm_click's UPPER
                                ; band reports for this row (SPEC.md 13.8.3):
                                ; its `inc al` then `add al, 5` makes On 6 and
                                ; Off 5, so the painter must agree or a press
                                ; on one row draws the OTHER one pressed
    mov ax, OS88UI_GRADIO
    or bl, bl                   ; set when the byte is NOT zero
    call cp_gnz
    lea dx, [bp+CPH_A1Y]        ; row 1: Off
    mov bh, 5
    or bl, bl
    call cp_rad
%endif

    jmp kretm_si

%endif

%ifdef DOCK_OPT
; -----------------------------------------------------------------------------
; cp_dock_paint - the Dock page (SPEC.md 31.13)
; in:  DI = pane left, BP = pane top; gfx lock held
; out: nothing (all registers preserved)
;
; No row greys: a side strip on a screen too short for every tile holds fewer
; and packs them (SPEC.md 30.5.1), so every edge is available on every adapter.
; -----------------------------------------------------------------------------
cp_dock_paint:


    call cp_lbl                 ; row 0
    dw cp_s_kbot, CP_PLX, CPK_R0Y + CP_PLDY
    call cp_lbl                 ; row 1
    dw cp_s_kleft, CP_PLX, CPK_R1Y + CP_PLDY
    call cp_lbl                 ; row 2
    dw cp_s_kright, CP_PLX, CPK_R2Y + CP_PLDY
    call cp_lbl                 ; the check box's label
    dw cp_s_kauto, CP_PLX, CPK_AY + CP_PLDY

    jmp cp_dock_ctls


; -----------------------------------------------------------------------------
; cp_dock_ctls - the three radios and the check box
; in:  DI = pane left, BP = pane top; gfx lock held
; out: nothing (all registers preserved)
;
; The dot is on the edge the strip STANDS on ([dock_side]), which is the
; setting's own edge (a byte from a future version stands at the bottom).
; -----------------------------------------------------------------------------
cp_dock_ctls:
    call kentm_si                ; KENT: push ax..si

    lea cx, [di+CP_PGX]         ; CX = glyph left x (every row)
    mov bl, [dock_side]

    lea dx, [bp+CPK_R0Y]        ; --- row 0: Bottom
%ifdef KERN_BIG
    mov bh, 1
%endif
    or bl, bl
    call cp_rad

    lea dx, [bp+CPK_R1Y]        ; --- row 1: Left
%ifdef KERN_BIG
    mov bh, 2
%endif
    cmp bl, DOCK_P_LEFT
    call cp_rad

    lea dx, [bp+CPK_R2Y]        ; --- row 2: Right
%ifdef KERN_BIG
    mov bh, 3
%endif
    cmp bl, DOCK_P_RIGHT
    call cp_rad

    lea dx, [bp+CPK_AY]         ; --- the check box: Auto-hide
%ifdef KERN_BIG
    mov bh, 4
%endif
    test byte [dock_cfg], DOCK_F_AUTO
    call cp_chk

    jmp kretm_si

; -----------------------------------------------------------------------------
; cp_dock_click - a click inside the Dock page
; in:  DI = pane left, BP = pane top, CX = pane-relative x (ignored),
;      DX = pane-relative y; gfx lock held by the caller
; out: nothing (flags only)
;
; A click that changes [dock_cfg] applies it on the spot (cw_dock_apply: the
; geometry, the drive column, every window refitted), is remembered at the
; close (SPEC.md 31.8) and posts [cp_dirty], whose wm_paint_all puts the strip
; up where it now stands and lays the desktop over where it stood. It does NOT
; redraw its own glyphs first: dock_apply's wm_refit can have moved this very
; window, so DI/BP may describe where the pane WAS, and the repaint the flag
; buys draws them in the right place anyway.
; -----------------------------------------------------------------------------
cp_dock_click:
    cmp dx, CPK_B0Y1
    jl .done
    cmp dx, CPK_B2Y2
    jg .auto                    ; below the group: the check box, or nothing

    mov al, DOCK_P_BOTTOM
    cmp dx, CPK_B0Y2
    jle .pset
    mov al, DOCK_P_LEFT
    cmp dx, CPK_B1Y2
    jle .pset
    mov al, DOCK_P_RIGHT
.pset:
    mov ah, al
%ifdef KERN_BIG
    call cp_ctli                ; ...and it IS the control: id 1, 2 or 3
    jc .done                    ; (SPEC.md 13.8.3)
%endif
    mov al, [dock_cfg]          ; the new byte: this edge, Auto-hide kept
    and al, ~DOCK_P_MASK & 0FFh
    or al, ah
    jmp short .change

.auto:
    cmp dx, CPK_AY1
    jl .done
    cmp dx, CPK_AY2
    jg .done
%ifdef KERN_BIG
    mov al, 4                   ; id 4
    call cp_ctl
    jc .done
%endif
    mov al, [dock_cfg]
    xor al, DOCK_F_AUTO

.change:
    mov ah, al                  ; the new byte in, AH = the byte it replaces
    xchg ah, [dock_cfg]         ; (the same byte back, when it is the same)
    cmp ah, al
    je .done                    ; already the setting: change nothing
    CPXF dock_apply             ; IN THIS IMAGE (KSW_SECT, kernel.asm)
    jnc .changed
    mov [dock_cfg], ah          ; failed enable: keep the working preference
    mov si, cp_dock_fail        ; the IMAGE's line: a toast copies it
    jmp sc_m_say
.changed:
    call cp_repost              ; remembered on close (SPEC.md 31.8)
                                ; ui_task repaints the world (SPEC.md 13)
                                ; ...and SAY SO once (SPEC.md 13.13)
.done:                          ; NO BANK: cp_item_click's is the page's
    ret                         ; (driver size pass 2)

TOASTSTR cp_dock_fail, 'Dock Module Unavailable'

%endif

%ifdef KERN_BIG
; =============================================================================
; Wallpaper page (SPEC.md 136.8), PANE-relative. kern_big, kern_emu, kern_mega.
; Seven radios of the Theme page's 16px pitch - None, then the six built-ins -
; and a framed swatch of the ground. The swatch is thm_desk over the frame:
; the LIVE wallpaper at this display's depth, laid by the desktop's own
; renderer, so the page reads no file and a paint cannot show a stale picture.
; =============================================================================
CPW_R0Y   equ 18                ; None's glyph top (the Theme page's)
CPW_ROWH  equ 16
CPW_NROW  equ 7
CPW_B0Y1  equ CPW_R0Y - 4       ; 14: row 0's band top; bands run on, 16 each
CPW_PX1   equ 138               ; the preview frame, outer: 76 x 52
CPW_PY1   equ CPW_R0Y
CPW_PX2   equ CPW_PX1 + 75
CPW_PY2   equ CPW_PY1 + 51
%if CPW_R0Y + (CPW_NROW - 1) * CPW_ROWH + CP_GW > CP_CH
%error "ctrl: the Wallpaper page's rows run past the pane (SPEC.md 136.8.2)"
%endif
%if CPW_PX2 > CP_PRGT
%error "ctrl: the Wallpaper page's preview runs past the pane's right edge"
%endif
CPW_BX1   equ CPW_PX1           ; Browse... (SPEC.md 136.12.5): the preview's
CPW_BX2   equ CPW_PX2           ; columns, the Theme page's corner rows
CPW_BY1   equ CP_CH - CPH_BTM - CPH_BTH  ; 110
CPW_BY2   equ CPW_BY1 + CPH_BTH - 1      ; 125: row 6's band ends here too
CPW_CBRW  equ CPW_NROW + 1      ; its control id, 8: the radios are 1..7
%if CPW_BY2 != CPW_B0Y1 + CPW_NROW * CPW_ROWH - 1
%error "ctrl: Browse... must end on the last radio band (SPEC.md 136.12.5)"
%endif

cp_wal_paint:
    call kentm_si
    cmp byte [cs:cp_wal_have], 0
    jne .probed
    call cp_wal_probe           ; once a panel: which built-ins are on the disk
.probed:
    xor si, si                  ; SI = the row's offset in cp_wal_nm
    mov dx, CPW_R0Y + CP_PLDY
.row:
    push si
    push dx
    mov ax, si
    shr al, 1                   ; AL = the row
    call cp_wal_ok
    call cp_pencf               ; GREYED when its file is not there (136.8.5)
    CPSTAGEX cp_wal_nm
    mov cx, CP_PLX
    call cp_runp
    pop dx
    pop si
    add dx, CPW_ROWH
    add si, 2
    cmp si, CPW_NROW * 2
    jb .row
    call cp_penlive
    call cp_wal_ctls
    lea ax, [di+CPW_PX1]
    lea bx, [bp+CPW_PY1]
    lea cx, [di+CPW_PX2]
    lea dx, [bp+CPW_PY2]
    call cp_penlive             ; a run clipped whole leaves the pen at its
    call KERNEL_SEG:cw_gfx_frame    ; GROUND, so set it outright
    lea ax, [di+CPW_PX1+1]
    lea bx, [bp+CPW_PY1+1]
    lea cx, [di+CPW_PX2-1]
    lea dx, [bp+CPW_PY2-1]
    call KERNEL_SEG:cw_thm_desk ; the ground, clipped by the window's region
    call cp_black               ; ...which leaves its own pen in [gfx_color]
    jmp kretm_si

; cp_wal_ctls - the seven radios, the live row's dot on
; in:  DI = pane left, BP = pane top; gfx lock held
; out: nothing (all registers preserved)
cp_wal_ctls:
    call kentm_si
    call cp_wal_live            ; BL = the live row (0FFh: none of them)
    inc bl                      ; ...as a control id, 1..7 (0FFh -> 0: none)
    lea dx, [bp+CPW_R0Y]
    xor al, al
.row:
    push ax
    push bx
    push dx
    lea cx, [di+CP_PGX]
    mov bh, al
    inc bh                      ; control id 1..7
    call cp_wal_ok              ; CF = greyed: the dot is drawn, dimmed
    mov ax, OS88UI_GRADIO
    adc ah, 0                   ; ...AH = OS88UI_DIS (1) or 0
    cmp bh, bl
    call cp_gz
    pop dx
    pop bx
    pop ax
    add dx, CPW_ROWH
    inc al
    cmp al, CPW_NROW
    jb .row
    call cp_wal_btn             ; ...and Browse... (SPEC.md 136.12.5)
    jmp kretm_si

; cp_wal_btn - the Browse... button, pressed if it is the one down (13.8.3).
; Never greyed: whether WALLIMP.O88 is anywhere is a disk question (136.12.3)
cp_wal_btn:
    CPBTN CPW_BX1, CPW_BY1, CPW_BX2, CPW_BY2, cp_s_wbrw, CPW_CBRW

; cp_wal_live - which radio is the live wallpaper? (SPEC.md 136.8.4)
; out: BL = 0 for None, 1..6 for a built-in, 0FFh for a file that is no row
;      (the gate's name is the .WAL header's, ended by a NUL or its padding);
;      every other register preserved
cp_wal_live:
    push ax
    push si
    push di
    push bp
    xor ax, ax
    call cp_wall_gate           ; AL = shown, SI = its name; CF = no gate
    mov bx, 0                   ; (a `mov` keeps CF)
    jc .out
    or al, al
    jz .out
    mov bx, 2                   ; row 1's offset
.row:
    mov di, [cs:bx + cp_wal_nm]
    push si
.c:
    mov al, [cs:di]
    inc di
    or al, al
    jz .end
    cmp al, [si]
    jne .no
    inc si
    jmp short .c
.end:
    test byte [si], 0DFh        ; ZF = a NUL or a space: the name ended too
.no:
    pop si
    je .found
    add bx, 2
    cmp bx, CPW_NROW * 2
    jb .row
    mov bl, 0FFh
    jmp short .out
.found:
    shr bx, 1
.out:
    pop bp
    pop di
    pop si
    pop ax
    ret

; cp_wal_click - a click inside the Wallpaper page (SPEC.md 136.8.4)
; in:  DI = pane left, BP = pane top, CX = pane-relative x (ignored),
;      DX = pane-relative y; gfx lock held by the caller
; out: nothing (flags only)
cp_wal_click:
    push ax
    cmp cx, CPW_BX1             ; --- Browse..., claimed only INSIDE its
    jl .rows                    ; rectangle and BEFORE the bands, which
    cmp cx, CPW_BX2             ; ignore x and run under it (136.12.5)
    jg .rows
    cmp dx, CPW_BY1
    jl .rows
    cmp dx, CPW_BY2
    jg .rows
    mov al, CPW_CBRW
    call cp_ctl                 ; it FIRES ON THE RELEASE: a window is no
    jc .done                    ; safe prefix action (13.6)
    mov al, WLG_BROWSE
    jmp short .go
.rows:
    mov ax, dx
    sub ax, CPW_B0Y1
    jl .done                    ; SIGNED, as every page (cp_onclick_x)
    mov cl, 4
    shr ax, cl                  ; the row: the bands are 16 tall
    cmp al, CPW_NROW
    jae .done
    call cp_wal_ok
    jc .done                    ; greyed is inert, press and release (47 rule 2)
    inc al                      ; control id 1..7
    call cp_ctl
    jc .done
    dec al
    push ax
    call cp_wal_live            ; BL = the live row
    pop ax
    cmp al, bl
    je .done                    ; already live: draw nothing, read nothing
    or al, al
    jz .none
    call cp_wal_path            ; SI = 'NAME.WAL', staged
    mov al, 1
    jmp short .go
.none:
    mov al, 2
.go:
    call cp_wall_gate           ; the read, the write and the repost are its
    jnc .done
    push si
    CPSTAGE cp_wal_fail
    call cp_toast
    pop si
.done:
    pop ax
    ret

; cp_wal_path - row AL (1..6)'s file, as the gate takes it: its name upper-cased
; with '.WAL' after it (SPEC.md 136.4 - a name with no '\' is in SYSTEM\WALLPAPR\)
; out: SI = cp_sbuf; clobbers AX, BX
cp_wal_path:
    CPSTAGEN cp_wal_nm
    mov bx, si
.u:
    mov al, [bx]
    or al, al
    jz .e
    and al, 0DFh
    mov [bx], al
    inc bx
    jmp short .u
.e:
    mov byte [bx], '.'
    mov word [bx+1], 'WA'
    mov word [bx+3], 'L'        ; 'L', then the NUL
    ret

; cp_wal_ok - may row AL (0 None, 1..6) be chosen? (SPEC.md 136.8.5)
; out: CF = 1 its file is not in SYSTEM\WALLPAPR\ (greyed); all else kept
cp_wal_ok:
    push ax
    push cx
    mov cl, al
    or al, al
    jz .ok                      ; None needs no file (CF = 0)
    mov al, [cs:cp_wal_have]    ; bit row-1 = present
    shr al, cl                  ; CF = bit row-1
    cmc
.ok:
    pop cx
    pop ax
    ret

; cp_wal_probe - which of the six files are on the boot volume? ONCE per panel
; (the module's scratch is zero at load). Bit 7 = probed, bit n-1 = row n there.
; A disk that cannot be read proves nothing, so then every row stays live
; (47 rule 3: grey a fact); a missing SYSTEM or WALLPAPR folder IS the fact.
; The user's volume and folder are banked and put back (SPEC.md 51.5.2.1).
cp_wal_probe:
    call kentm_si               ; ...and DI: kretm_di's frame (-6, vsp1)
    push di
    CSDO mov byte [CSEG cp_wal_have], 0FFh
    CPXC drv_vol_bank
    CPXC drv_mounted
    jc .back                    ; unknown: all live
    CSDO mov byte [CSEG cp_wal_have], 80h
    CPSTAGE cp_wsys
    call cp_wal_cd
    jc .back
    CPSTAGE cp_wwp
    call cp_wal_cd
    jc .back
    mov di, 1
.r:
    mov ax, di
    call cp_wal_path            ; SI = 'NAME.WAL', staged
    call COLD_SEG:dwf_dskw_stat
    jc .nx
    mov cx, di
    dec cx
    mov al, 1
    shl al, cl
    CSDO or [CSEG cp_wal_have], al
.nx:
    inc di
    cmp di, CPW_NROW
    jb .r
.back:
    CPXC drv_vol_back
    jmp kretm_di

; cp_wal_cd - stand in the folder SI (staged) of the boot volume; CF = 1 not
cp_wal_cd:
    call COLD_SEG:dwf_dskw_stat
    jc .r
    test al, 10h
    jz .no                      ; a FILE of that name
%ifdef OS88_FAT32
    mov ax, bx
    or ax, [dsk_ch]             ; CLU_TAX as one OR
                                ; (AX is 0 on .no as it was, and AL is
                                ; reloaded: kern_mega size pass 3, -5)
%else
    or bx, bx
%endif
    jz .no
    mov al, [dsk_bootvol]
    call COLD_SEG:dskf_dsk_goto
.r:
    ret
.no:
    stc
    ret

; -----------------------------------------------------------------------------
; cp_brw_done - the Browse dialog's answer (SPEC.md 136.12.3), entered FAR from
; modc_e_ondrag's head (it ends in kretf_bp)
; in:  AL = the mode, SI = the panel's window, DI = fdlg_name (the chosen bare
;      8.3 name), DX:CX = its size; the gfx lock held, the dialog down, the
;      chosen volume and folder CURRENT (SPEC.md 38.6, 38.7 step 7)
; out: nothing; every register kept
;
; A PNG or a JPEG (by EXTENSION) starts WALLIMP.O88 with it as its document by
; the double-click's own route - POSTED, because this runs under the gfx lock
; and a launch wants it free (assoc_post's reason). ANYTHING ELSE is offered
; to CPG_WALL's HERE as a .WAL, whose checks are the refusal: a file that is
; not one - too long, or any field wrong - is WLR_BAD before it changes a thing.
; -----------------------------------------------------------------------------
cp_brw_done:
    call kentm_bp
    mov bx, di
.dot:
    mov al, [bx]
    inc bx
    or al, al
    jz .wal                     ; no extension: not a picture
    cmp al, '.'
    jne .dot
    mov si, cp_brw_ext
.row:
    mov ax, [cs:si]
    cmp ax, [bx]
    jne .next
    mov al, [cs:si+2]
    cmp al, [bx+2]
    je .pic
.next:
    add si, 3
    cmp si, cp_brw_ext + 9
    jb .row
.wal:
    mov si, di
    mov al, WLG_HERE            ; read where the dialog stands, checked,
    call cp_wall_gate           ; written and shown - or nothing changes
    jnc .out
    mov si, cp_brw_nty          ; 'Not a PNG, JPG or WAL'
    cmp al, WLR_BAD
    je .say
.fail:
    mov si, cp_wal_fail
.say:
    call cp_stage
    call cp_toast
.out:
    jmp kretf_bp

    ; --- a PNG or a JPEG: WALLIMP.O88, with the picture (SPEC.md 136.12.3) --
.pic:
    mov si, di                  ; THE LOCATOR (21.5.3.3), from where the
    mov di, assoc_doc           ; dialog stands - before anything moves
    mov cx, FD_NAMEMAX + 1
    CPXC dsk_ncopy
    mov ax, [dsk_cwd]
    mov [assoc_dclus], ax
%ifdef OS88_FAT32
    mov ax, [dsk_cwd+2]
    mov [assoc_dcluh], ax
%endif
    mov al, [disk_drive]
    mov [assoc_ddrv], al
    CPSTAGE cp_brw_stem         ; THE SLOT: WALLIMP declares no extension, so
    CPXC assoc_stem_of          ; no harvest made it one - taken by its stem,
    mov si, di                  ; padded into assoc_stemb (app_new's input)
    CPXC assoc_app_get          ; AL = the slot (an old one by name)
    jc .fail                    ; every slot taken
    cbw
    xchg bx, ax                 ; BX = the slot, BH = 0
    cmp byte [assoc_drv+bx], 0FFh
    jne .post                   ; seen before: its hint stands
    push bx                     ; NEVER SEEN: the hint is the boot volume's
    CPXC drv_vol_bank           ; SYSTEM\ - rung 1 re-checks the name there
    CPXC drv_mounted
    jc .back
    CPSTAGE cp_wsys
    call cp_wal_cd              ; standing in it (the page's own probe walk)
    jc .back
    pop bx
    push bx
    CPXC assoc_hint_here        ; [disk_drive]:[dsk_cwd] into slot BL's hint
.back:
    CPXC drv_vol_back
    pop bx
.post:
    mov [assoc_dapp], bl        ; POSTED: ui_task's next pass runs assoc_run,
    mov word [assoc_pwin], ASSOC_PWBANK ; which finds the program (54.4.2) or
    inc byte [ui_post]          ; says 'Needs WALLIMP.O88' (54.4.1)
    jmp kretf_bp

TOASTSTR cp_wal_fail, 'Wallpaper unavailable'
TOASTSTR cp_brw_nty, 'Not a PNG, JPG or WAL'
cp_brw_ext:  db 'PNGJPGJPE'     ; the pictures Browse hands to WALLIMP
CPS cp_brw_stem, 'WALLIMP'      ; the importer's stem (assoc_stem_of pads it)
CPS cp_s_wbrw, 'Browse...'
CPS cp_wsys, 'SYSTEM'
CPS cp_wwp, 'WALLPAPR'
CPS cp_s_wal, 'Wallpaper'
%ifdef OS88_DRIVERS
cp_wn0      equ cp_fdm1         ; 'None': the Floppy page's menu item, the
%else                           ; same five bytes in this image
CPS cp_wn0, 'None'
%endif
CPS cp_wn1, 'Bricks'
CPS cp_wn2, 'Weave'
CPS cp_wn3, 'Circuit'
CPS cp_wn4, 'Floppies'
CPS cp_wn5, 'Waves'
CPS cp_wn6, 'Stone'
cp_wal_nm: dw cp_wn0, cp_wn1, cp_wn2, cp_wn3, cp_wn4, cp_wn5, cp_wn6
section .modcb
cp_wal_have: resb 1             ; cp_wal_probe's answer; 0 = not probed yet
section .modu
%endif

; =============================================================================
; Keyboard page (SPEC.md 31.16). Its pick is staged in module scratch;
; the outer callback loads only after the page procedure has returned.
CPQ_R0Y equ 22
CPQ_ROWH equ 14
CPQ_NROW equ 5
CPQ_SY1 equ 108
CPQ_SY2 equ 121
CPQ_TEXTX equ 6
CPQ_TEXTY equ 111
CPQ_CELLS equ 24

section .modcb
cp_key_state: resb CPQ_CELLS + 2  ; independent of desktop/settings saves
%ifdef KERN_BIG
cp_wide:    resb 1              ; 1 = the wide face is up (SPEC.md 135.2):
                                ; written by cpg_open and cp_wclose alone,
                                ; zero in the file tail, so a re-adopted
                                ; image starts compact
%endif
section .modu
cp_key_len equ cp_key_state
cp_key_pending equ cp_key_state + 1
cp_key_text equ cp_key_state + 2

cp_key_paint:
    lea cx, [di+CP_PLX]         ; the labels' x, and row 0's baseline: cp_run
    lea dx, [bp+CPQ_R0Y + CP_PLDY]  ; keeps both, so the loop steps DX (the
    xor bx, bx                  ; Sound page's shape - driver size pass 2)
.row:
    mov si, bx
    CPSTAGEX cp_key_names
    call cp_run
    add dx, CPQ_ROWH
    inc bx
    inc bx
    cmp bx, CPQ_NROW * 2
    jb .row
    call cp_key_ctls
    call cp_blbl                ; the radios' glyphs leave their own pen
    dw cp_s_ktype, CP_PMX, 96
    lea ax, [di+2]
    lea cx, [di+217]
    lea bx, [bp+CPQ_SY1]
    lea dx, [bp+CPQ_SY2]
    call cp_penlive             ; a run clipped whole leaves the pen at its
    call KERNEL_SEG:cw_gfx_frame    ; GROUND (font_run), so set it outright
    call cp_key_sample
    call cp_blbl                ; ...and so does the sample's
    dw cp_s_ksave, CP_PMX, 122
    ret

cp_key_ctls:
    call kentm_si
    xor ax, ax                  ; QUERY never loads the keyboard module
    call COLD_SEG:kl_control_x
    mov bl, al
    xor al, al
.row:
    call cp_key_dot
    inc al
    cmp al, CPQ_NROW
    jb .row
    jmp kretm_si

; AL=row, BL=selected layout. Existing radio glyph/pressed-state machinery.
cp_key_dot:
    call kentm_si
    mov bh, al
    mov ah, CPQ_ROWH
    mul ah
    lea dx, [bp+CPQ_R0Y]
    add dx, ax
    lea cx, [di+CP_PGX]
    mov al, bh
    inc bh                      ; control IDs 1..5
    cmp al, bl
    call cp_rad
    jmp kretm_si

cp_key_sample:
    mov bx, cp_sbuf
    mov cx, CPQ_CELLS
    mov al, ' '
.pad:
    mov [bx], al
    inc bx
    loop .pad
    mov byte [bx], 0
    xor bx, bx                  ; (CH is 0 already: .pad's loop ran CX out)
    mov cl, [cs:cp_key_len]
    jcxz .draw
.copy:
    mov al, [cs:bx+cp_key_text]
    mov [bx+cp_sbuf], al
    inc bx
    loop .copy
.draw:
    lea cx, [di+CPQ_TEXTX]
    lea dx, [bp+CPQ_TEXTY]
    mov si, cp_sbuf
    jmp cp_brun

cp_key_click:
    cmp cx, CP_PGX
    jl .out
    cmp cx, CP_PRGT
    jg .out
    sub dx, CPQ_R0Y
    jl .out
    cmp dx, CPQ_NROW * CPQ_ROWH
    jae .out
    mov ax, dx
    mov bl, CPQ_ROWH
    div bl
%ifdef KERN_BIG
    call cp_ctli                ; arm on press, choose only on matching release
    jc .out
%endif
    inc al                      ; zero means no staged transaction
    CSDO mov [CSEG cp_key_pending], al
.out:                           ; NO BANK: cp_item_click's is the page's
    ret                         ; (driver size pass 2)

cp_key_apply:
    mov bl, [cs:cp_key_pending]
    or bl, bl
    jz .out
    CSDO mov byte [CSEG cp_key_pending], 0
    dec bl
    xor ax, ax
    call COLD_SEG:kl_control_x
    cmp al, bl
    je .out                     ; picking the current layout owes no write
    mov bh, al                  ; old dot, only redrawn after successful SET
    mov ah, bl
    mov al, 1                   ; SET preserves prior choice on failure
    call COLD_SEG:kl_control_x
    jc .failed
    call cp_wdset
    mov bl, al                  ; selected row after commit
    mov al, bh
    call cp_key_dot
    mov al, bl
    jmp cp_key_dot
.failed:
%ifdef KERN_BIG
    mov si, cp_s_kfailed        ; the IMAGE's line (sc_m_say: a toast copies
    jmp sc_m_say                ; it) - driver size pass 2
%else
    CPSTAGE cp_s_kfailed
    push es
    push ds
    pop es
    xor cx, cx
    KDOOR toast_show
    pop es
%endif
.out:
    ret

cp_key_key:
    xor bx, bx
    mov bl, [cs:cp_key_len]
    cmp al, 27
    je .clear
    cmp al, 8
    je .back
    cmp al, 32
    jb .out
    cmp al, 127
    je .out
    cmp bl, CPQ_CELLS
    jae .out
    test al, 0x80
    jz .put
    push ax                     ; HOLD before accepting an extended byte
    mov al, 2                   ; FFh is private Control Panel ownership
    mov dh, 0xFF
    call COLD_SEG:kl_control_x
    pop ax
    jc cp_key_apply.failed      ; dropped, and said as a refused SET is
.put:
    CSDO_ON                     ; (one run: kern_mega size pass 3)
    mov [CSEG bx+cp_key_text], al
    inc bl
    mov [CSEG cp_key_len], bl
    CSDO_OFF
    jmp cp_key_sample
.back:
    or bl, bl
    jz .out
    dec bl
    jmp short .cut
.clear:
    xor bl, bl
.cut:
    CSDO mov [CSEG cp_key_len], bl
    mov cx, bx
    jcxz .release
.scan:
    dec bx
    test byte [cs:bx+cp_key_text], 0x80
    jnz .draw
    loop .scan
.release:
    mov al, 3                   ; no remaining extended sample bytes
    mov dh, 0xFF
    call COLD_SEG:kl_control_x
.draw:
    jmp cp_key_sample
.out:
    ret

cp_key_names: dw cp_key_bios, cp_key_us, cp_key_es, cp_key_la, cp_key_fr
CPS cp_key_bios, 'BIOS default'
CPS cp_key_us, 'US QWERTY'
CPS cp_key_es, 'Spanish (Spain)'
CPS cp_key_la, 'Latin American Spanish'
CPS cp_key_fr, 'French AZERTY'
CPS cp_s_ktype, 'Type here (Esc clears)'
%ifdef OS88_DRIVERS
CPS cp_s_ksave, 'Saved when panel closes'
%else
CPS cp_s_ksave, 'Until the next restart'
%endif
TOASTSTR cp_s_kfailed, 'Keyboard not loaded'

%include "cpbak.inc"            ; the Backup page (SPEC.md 31.17), in .modu

%ifdef OS88_DRIVERS
; =============================================================================
; The Floppy page (SPEC.md 31.14)
;
; Five drop-downs over SYSTEM.CFG's 'FD' record: one per unit a machine can
; claim, Auto / None / 5.25 / 3.5, and the read bound, Auto / Track /
; Cylinder - Cylinder being how a 286 and up, which never runs the canary,
; gets the cylinder run at all (SPEC.md 31.14). The page
; EDITS THE RECORD AND NOTHING ELSE - the bytes live in drv_cfg alone, nothing
; resident reads them, and ovl_fdd_apply applies them at the next boot, which
; is when the detection they override runs. So the caption says restart, and
; a pick costs no kernel code at all.
; =============================================================================

; -----------------------------------------------------------------------------
; cp_fdd_paint - the Floppy page
; in:  DI = pane left, BP = pane top (pane white, lock held)
; out: nothing (all registers preserved)
; -----------------------------------------------------------------------------
cp_fdd_paint:


    xor bx, bx                  ; BL = the row
.row:
    cmp bl, 4
    je .rlab
    CPSTAGE cp_s_fdrv           ; 'Drive A:', lettered below
    call cp_fdltr
    mov [cp_sbuf + CPF_LTR], al
    jmp short .lab
.rlab:
    CPSTAGE cp_s_frd
.lab:
    call cp_fdy                 ; DX = the row's box top
    add dx, 3
    lea cx, [di+CPF_LX]
    call cp_run

    call cp_fdy                 ; --- the box: its frame and its arrow
    push bx
    mov bx, dx                  ; y1
    add dx, CPF_BH - 1          ; y2
    lea ax, [di+CPF_BX1]
    lea cx, [di+CPF_BX2]
    call cp_penlive             ; a run clipped whole leaves the pen at its
    call KERNEL_SEG:cw_gfx_frame    ; GROUND (font_run), so set it outright
    mov ax, cx
    sub ax, CP_DSW
    mov si, CP_TRI_DN           ; the Drivers page's down arrow
    call cp_drv_tri
    pop bx
    clc                         ; the ground is the pane's: no tail to clear
    call cp_fdcap
    inc bx
    cmp bl, 5
    jb .row

    call cp_lbl
    dw cp_s_fcap, CP_PMX, CPF_CAPY

    ret

; -----------------------------------------------------------------------------
; cp_fdd_click - a press inside the Floppy page
; in:  DI = pane left, BP = pane top, CX/DX = pane-relative; lock held
; out: nothing (all registers preserved)
;
; A box is a SELECTING site (cp_ctl id 0, SPEC.md 13.8.3): it acts on the
; PRESS, because the popup it opens IS the rest of the gesture - menu_drop
; follows the held button and returns at the release. So the drag and the
; release find nothing armed and do nothing. The label beside a box is part
; of its row, as a radio's is.
; -----------------------------------------------------------------------------
cp_fdd_click:
    cmp cx, CPF_BX2
    jg .done
    mov ax, dx
    sub ax, CPF_R0Y
    jl .done
    mov bl, CPF_ROWH
    div bl                      ; AL = the row, AH = where in it
    cmp ah, CPF_BH
    jae .done                   ; the gap between two boxes
    cmp al, 4
    ja .done
    mov bl, al                  ; BL = the row, for good

    xor al, al
    call cp_ctl                 ; id 0: acts on the press only
    jc .done

    push bx
    call cp_fdy
    add dx, CPF_BH              ; the list hangs under the box...
    lea cx, [di+CPF_BX1]
                                ; ...from its left edge
    call cp_fdstg               ; BX = the item array, AX = the count
    KDOOR menu_popup              ; CF = 1 nothing chosen, else AL = the pick
    pop bx
    jc .done

    mov ah, al                  ; AH = the pick
    cmp bl, 4
    jne .drv
    cmp ah, [drv_cfg+CFG_FDR]
    je .done
    mov [drv_cfg+CFG_FDR], ah
    mov byte [cp_fdbsd], 1   ; ...and the boot sector's byte is owed too
    jmp short .changed
.drv:
    mov cl, bl
    shl cl, 1                   ; CL = this unit's shift
    mov al, 3
    shl al, cl                  ; AL = its mask
    shl ah, cl                  ; AH = the pick, in place
    mov dl, [drv_cfg+CFG_FDD]
    mov dh, dl
    not al
    and dl, al
    or dl, ah
    cmp dl, dh
    je .done
    mov [drv_cfg+CFG_FDD], dl
.changed:
    call cp_wdset               ; remembered on close (SPEC.md 31.8)
    stc                         ; the old caption may be longer
    jmp cp_fdcap
.done:                          ; NO BANK: cp_item_click's is the page's
    ret                         ; (driver size pass 2)

; -----------------------------------------------------------------------------
; cp_fdcap - row BL's box caption, the setting it holds
; in:  BL = the row, CF = 1 to clear what a longer caption left to its right;
;      DI = pane left, BP = pane top; lock held
; out: nothing (all registers preserved)
;
; The caption is one opaque run and the tail is ONE fill of what it did not
; cover, up to the arrow - so a changed pick writes each pixel once. A page
; paint passes CF = 0: cp_page has already laid that ground. (Padding every
; caption to its menu's longest would delete the tail, and does not fit:
; the Reads menu would stage 33 bytes into cp_sbuf's 28.)
; -----------------------------------------------------------------------------
cp_fdcap:
    call kentm_si                ; KENT: push ax..si
    pushf
    call cp_fdy                 ; DX = the box top
    call cp_fdval               ; AL = the setting
    cbw
    shl ax, 1
    xchg si, ax                 ; SI = its slot in the menu's pointer array
    call cp_fdstg               ; its menu, whose strings are its captions
    mov si, [si + cp_sbuf]      ; SI -> the staged caption
    mov bx, dx                  ; BX = the box top, for the tail
    add dx, 3
    lea cx, [di+CPF_BX1 + 4]
    call cp_brun
    popf
    jnc .out
.len:                           ; CX += 8 per cell of the caption
    cmp byte [si], 0
    je .tail
    inc si
    add cx, 8
    jmp short .len
.tail:
    xchg ax, cx                 ; x1 = where the run ended
    inc bx                      ; y1 = inside the frame
    lea cx, [di+CPF_BX2 - CP_DSW + 3]
                                ; x2 = short of the arrow
    lea dx, [bx+CPF_BH - 3]
                                ; y2 = inside the frame
    call cp_penlive             ; ...undithered
    call cp_wfill
    call cp_black
.out:
    jmp kretm_si

; cp_fdy - row BL's box top, absolute: DX = BP + CPF_R0Y + BL*CPF_ROWH
cp_fdy:
    push ax
    mov al, CPF_ROWH
    mul bl
    add ax, bp
    add ax, CPF_R0Y
    xchg dx, ax
    pop ax
    ret

; cp_fdval - row BL's setting: AL = 0..3 for a unit, 0..2 for the reads
cp_fdval:
    mov al, [drv_cfg+CFG_FDR]
    cmp bl, 4
    je .rd
    push cx
    mov cl, bl
    shl cl, 1
    mov al, [drv_cfg+CFG_FDD]
    shr al, cl
    pop cx
    and al, 3
    ret
.rd:
    cmp al, 3
    jb .ok
    xor al, al                  ; a future byte: Auto, which is what
.ok:                            ; ovl_fdd_apply does with it
    ret

; -----------------------------------------------------------------------------
; cp_fdltr - the letter unit BL goes by: AL
;
; The row's own letter when the unit has one, since that is what the desktop
; calls it. A unit with no row reads as the letter it would be given -
; dsk_flop_add_x's order, where C: belongs to the hard disk - which is the
; letter a forced unit gets at the next boot on a machine that has not
; already put something there.
; -----------------------------------------------------------------------------
cp_fdltr:
    push bx
    push cx
    mov al, bl
    cmp al, 2
    jb .dflt
    inc ax                      ; units 2 and 3 skip C:
.dflt:
    add al, 'A'
    mov cl, bl
    mov bx, dsk_vtab
    mov ah, 'A'
.f:
    cmp byte [bx+DV_KIND], DVK_BIOS
    jne .n
    cmp [bx+DV_UNIT], cl
    jne .n
    mov al, ah
    jmp short .o
.n:
    inc ah
    add bx, DV_SIZE
    cmp bx, dsk_vtab + DVOL_MAX*DV_SIZE
    jb .f
.o:
    pop cx
    pop bx
    ret

; -----------------------------------------------------------------------------
; cp_fdstg - stage row BL's menu into cp_sbuf, pointers and strings together
; in:  BL = the row
; out: BX = the item array (cp_sbuf), AX = the item count
;
; menu_popup reads its items through DS (SPEC.md 12.4: every popup is the
; kernel's own), and an image's strings are CS-relative (SPEC.md 2.8.6) - so
; the whole menu is copied down, laid out in the image EXACTLY as it lands,
; pointers already naming cp_sbuf. The caption painter uses the same copy.
; -----------------------------------------------------------------------------
cp_fdstg:
    push cx
    push si
    push di
    mov di, cp_sbuf
    xor si, si
    mov cx, CPF_MDN
    mov al, 4                   ; AL = the count, and the row it starts at
    cmp bl, al
    jb .c
    mov si, CPF_MRO
    mov cx, CPF_MRN
    mov al, 3
.c:
    mov ah, [cs:si + cp_fdmd]
    mov [di], ah
    inc si
    inc di
    loop .c
    cbw
    mov bx, cp_sbuf
    pop di
    pop si
    pop cx
    ret

; The two menus, each laid out as it lands in cp_sbuf. Item n IS setting n.
cp_fdmd:
    dw cp_sbuf + (cp_fdm0 - cp_fdmd), cp_sbuf + (cp_fdm1 - cp_fdmd)
    dw cp_sbuf + (cp_fdm2 - cp_fdmd), cp_sbuf + (cp_fdm3 - cp_fdmd)
cp_fdm0: db 'Auto', 0
cp_fdm1: db 'None', 0
cp_fdm2: db '5.25', 0
cp_fdm3: db '3.5', 0
cp_fdmr:
    dw cp_sbuf + (cp_fdr0 - cp_fdmr), cp_sbuf + (cp_fdr1 - cp_fdmr)
    dw cp_sbuf + (cp_fdr2 - cp_fdmr)
cp_fdr0: db 'Auto', 0
cp_fdr1: db 'Track', 0
cp_fdr2: db 'Cylinder', 0
cp_fdend:
CPF_MDN   equ cp_fdmr - cp_fdmd
CPF_MRO   equ cp_fdmr - cp_fdmd
CPF_MRN   equ cp_fdend - cp_fdmr
%if CPF_MDN > CP_SBUF || CPF_MRN > CP_SBUF
%error "ctrl: a Floppy page menu does not fit cp_sbuf (SPEC.md 31.14)"
%endif

CPS cp_s_fdrv,  'Drive A:'
CPF_LTR   equ 6                 ; ...where the letter sits in it
CPS cp_s_frd,   'Reads:'
CPS cp_s_fcap,  'Applies at the next restart'

%endif
; -----------------------------------------------------------------------------
; cp_sched_click - a click inside the Scheduler page
;
; in:  DI = pane left, BP = pane top, CX = pane-relative x (ignored),
;      DX = pane-relative y; gfx lock held by the caller
; out: nothing
; clobbers: nothing (flags only; leaves [gfx_color] = CBLACK when the mode
;           actually changed, untouched otherwise)
; The x coordinate is ignored: the two hit bands span the whole pane, so the
; glyph and its label both select the row, and so does the gutter left of
; the pane (SPEC.md 31.2). Comparisons are SIGNED - see cp_onclick_x. A hit on
; the row that is ALREADY live does nothing at all; a hit that changes the
; mode sets it, redraws ONLY the two glyphs and posts [cp_dirty] so ui_task
; repaints the windows that quote the mode (SPEC.md 13/14).
; -----------------------------------------------------------------------------
cp_sched_click:
    cmp dx, CP_B0Y1             ; outside both bands (the heading above and
    jl .done                    ; the caption below included): nothing
    cmp dx, CP_B1Y2
    jg .done

    mov al, 1                   ; lower band = Cooperative
    cmp dx, CP_B0Y2
    jg .set
    dec ax                      ; upper band = Pre-emptive (AL 1 -> 0)
.set:                           ; AL = the mode this row selects...
%ifdef KERN_BIG
    call cp_ctli                ; ...and it IS the control: id 1 or 2
    jc .done                    ; (SPEC.md 13.8.3) - AL kept
%endif
    cmp al, [sch_coop]          ; the live mode (SPEC.md 8.2)
    je .done                    ; that row is already live: change nothing
    pushf                       ; cp_schset (sched.inc), written at its one
    cli                         ; caller: no tick between the two stores, and
    mov [sch_coop], al          ; AL already 0 or 1 - live on the next tick
    mov byte [sch_hold], SCH_WD_TICKS   ; (SPEC.md 8.2), the incoming mode
    popf                        ; with a full watchdog budget
    call cp_repost              ; ...and remembered on close (31.8)
                                ; ui_task step 3 repaints the About box's
                                ; ...and SAY SO once (SPEC.md 13.13)
                                ; third line and any other mode-quoting
                                ; window, outside the lock (SPEC.md 13)
    jmp cp_radios               ; the two glyph boxes only
.done:                          ; (no register is banked: see cp_item_click)
    ret

; -----------------------------------------------------------------------------
; cp_radios - draw both radio glyphs, the live mode's one filled
;
; in:  DI = pane left, BP = pane top; caller holds the gfx lock
; out: nothing
; clobbers: nothing (flags only; leaves [gfx_color] = CBLACK)
; Both glyphs are always drawn, so this doubles as the redraw path after a
; mode change: os88ui_glyph white-fills its own 12x12 box first, which is what
; lets cp_sched_click repaint in place without touching the rest of the page.
; -----------------------------------------------------------------------------
cp_radios:
    call kentm_si                ; KENT: push ax..si

    mov al, [sch_coop]          ; AL = 0 pre-emptive, 1 cooperative
    mov bl, al                  ; BL = the row whose glyph is filled

    lea cx, [di+CP_PGX]         ; the pen is os88ui_glyph's now, taken from
                                ; AH so the colour and [gfx_dis] cannot be set
    lea dx, [bp+CP_PR0Y]        ; apart (SPEC.md 47 rule 1). Row 0 Pre-emptive and
                                ; row 1 Cooperative, ids 1 and 2 (13.8.3);
                                ; AH = 0: neither mode is ever refused
%ifdef KERN_BIG
    mov bh, 1
%endif
    test bl, bl
    call cp_rad
    add dx, CP_PROWH
%ifdef KERN_BIG
    mov bh, 2
%endif
    cmp bl, 1
    call cp_rad
    jmp kretm_si

; =============================================================================
; Display page (SPEC.md 31.10/39.11) - which adapter, and where display 1 sits
; =============================================================================

; -----------------------------------------------------------------------------
; cp_vid_rowok - does this machine have adapter AL? (module internal)
; in:  AL = a VID_* kind
; out: CF = 0 yes, CF = 1 no
; clobbers: nothing (flags)
; -----------------------------------------------------------------------------
cp_vid_rowok equ vid_avail_test ; in this image (KSW_SECT, kernel.asm): the
                                ; same contract, so the name is the routine's
                                ; (driver size pass 2: -4 and a call a row)

; -----------------------------------------------------------------------------
; cp_vid_pick - the pending adapter, resolved (module internal)
; in:  nothing
; out: AL = [cp_vsel], normalised to something this machine can actually do
; clobbers: AL, flags
;
; 0FFh means "whatever is running", which is the boot value; so does any kind
; the machine turns out not to have, which is what a settings byte written on
; a machine with a card this one does not have decays to. Both are repaired
; here rather than at the twelve places that read the byte.
; -----------------------------------------------------------------------------
cp_vid_pick:
    mov al, [cp_vsel]
    call cp_vid_rowok
    jnc .out
    mov al, [vid_kind]
    mov [cp_vsel], al
.out:
    ret

; -----------------------------------------------------------------------------
; cp_vid_slot - which adapter is drawn in row slot AL? (module internal)
;
; in:  AL = slot, 0..2 (the visible row, top to bottom - THREE is still the
;      most any machine has, VID_VGA and VID_EGA being mutually exclusive at
;      detection, so the bands below are still laid out for three)
; out: AL = the VID_* kind in it, CF = 0; CF = 1 = that slot has no row
; clobbers: AL, flags
;
; THE PAINT AND THE CLICK BOTH GO THROUGH THIS, which is the fm_hit argument
; of SPEC.md 22.2: the rows are COMPACTED - a machine with a Hercules and a
; CGA and no VGA draws them in slots 0 and 1, not 1 and 2 with a hole at the
; top - so "which kind is this row" is real arithmetic over [vid_avail] and
; not the identity. Two copies of it would be two opinions about what the
; user just clicked on.
; -----------------------------------------------------------------------------
cp_vid_slot:
    push bx
    push cx
    mov ch, al                  ; CH = the slot wanted
    xor cl, cl                  ; CL = slots filled so far
    xor bl, bl                  ; BL = the kind being considered
.n:
    mov al, bl
    call cp_vid_rowok
    jc .skip
    cmp cl, ch
    je .hit
    inc cl
.skip:
    inc bl
    cmp bl, VID_KIND_MAX + 1    ; VID_VGA / VID_HERC / VID_CGA / VID_EGA, and
    jb .n                       ; VID_VESA with the external renderer
    cmc                         ; CF = 1: fewer rows than the slot asked for
.hit:                           ; (je: CF = 0) - one tail, driver size pass 2
    mov al, bl
    pop cx
    pop bx
    ret

; -----------------------------------------------------------------------------
; cpf_vidok - has the Set Primary button anything to do? (far, internal)
; in:  nothing
; out: CF = 0 yes, CF = 1 no (the dot is already on the running adapter)
; clobbers: nothing (flags)
;
; The SPEC.md 31.3 idiom: one predicate, read by the greying and by the
; click's refusal, so the two agree by construction. It had a third reader -
; the caption, which said WHY the button was grey - until SPEC.md 31.10.3
; made that line constant; two readers is still the reason this is a routine.
; -----------------------------------------------------------------------------
cpf_vidok:
    push ax
    call cp_vid_pick
%ifdef VID_EXT
    cmp al, VID_VESA            ; the VESA row, with the VESA display running
    jne .plain                  ; (SPEC.md 120.6): there IS something to do
    cmp byte [vid_kind], VID_VESA   ; when the class asked for is not the one
    jne .plain                  ; running - and Auto (0) is never "not": the
    mov al, [drv_cfg+CFG_VE]    ; driver's pick for Auto IS what runs
    or al, al
    jz .same
    cmp al, [vx_class]
    je .same
    pop ax
    clc
    ret
.same:
    pop ax
    stc
    ret
.plain:
%endif
    sub al, [vid_kind]          ; 0 = the running adapter...
    cmp al, 1                   ; ...which is CF = 1, and nothing else is
    pop ax                      ; POP does not touch flags
    ret

; -----------------------------------------------------------------------------
; cp_vid_rows - the radio rows: glyph and label, one per available adapter
; in:  DI = pane left, BP = pane top; gfx lock held
; out: nothing; DI and BP kept, AX..SI NOT (driver size pass 2): every caller
;      is a page proc, whose bank is cp_item_paint's or cp_item_click's, or
;      cp_tick_x, which banks for itself, and none reads them after; leaves [gfx_color] = CBLACK
;
; The label is drawn BEFORE the glyph because both want SI - the name out of
; cp_vidnam, then AX becomes the glyph's own argument - and os88ui_glyph
; fills its own box white
; first, so nothing is left half-erased between the two.
;
; cp_vid_dots is the same walk with NO LABEL: a row's click moves the dot,
; and the labels beside it are the same pixels they were - redrawing them
; was a font_run of up to 16 cells a row, ~10-15 ms each on the XT, for
; nothing (PERFORMANCE.md rule 1; driver size pass 2's speed half). SI = -1
; is the mode: a label stages into SI, which is then cp_sbuf, never -1.
; -----------------------------------------------------------------------------
cp_vid_dots:
    mov si, -1                  ; no labels
    jmp short cp_vid_rows.pick
cp_vid_rows:
%ifdef VID_EXT
    call cp_vid_vxlabel         ; 'Vesa WxHxB' for the row, from the class
%endif                          ; chosen or the mode running (SPEC.md 120.6)
    xor si, si                  ; (not -1: the labels too)
.pick:
    call cp_vid_pick            ; [cp_vsel] now names a row that exists
    xor bl, bl                  ; BL = slot
.r:
    mov al, bl
    call cp_vid_slot
    jc .done
    mov bh, al                  ; BH = the kind in this slot

    mov al, bl                  ; DX = this row's glyph top
    mov cl, CPV_ROWH
    mul cl                      ; AX = slot * pitch (mul r/m8: AX = AL * op)
    lea dx, [bp+CPV_R0Y]
    add dx, ax

    cmp si, -1                  ; cp_vid_dots: the glyph alone
    je .glyph
    mov al, bh                  ; --- the label: a VID_* kind, < 128
    CPSTAGEN cp_vidnam
    call cp_black
    lea cx, [di+CP_PLX]
    push dx
    add dx, CP_PLDY
    call cp_run
    pop dx
.glyph:
    mov ax, OS88UI_GRADIO       ; --- the glyph (AH = 0: a listed adapter is
    cmp bh, [cp_vsel]           ; one the machine has, so no row refuses)
    jne .g
    mov al, OS88UI_GRADIO | OS88UI_GON
.g:
    lea cx, [di+CP_PGX]         ; NO down state here: an adapter row SELECTS,
                                ; which is a safe prefix action, so it keeps
    call cp_gemit                ; the press (SPEC.md 13.6/13.8.3)
    inc bl
    cmp bl, CPV_NROWS
    jb .r
.done:
    ret

%ifdef VID_EXT
; -----------------------------------------------------------------------------
; cp_vid_vxlabel - the VESA row's label, composed: 'Vesa ' then the class the
;                  settings file asks for, else the mode running when the
;                  display is the VESA one, else 'auto' (SPEC.md 120.6)
; clobbers: ax, bx, cx, dx (flags); DI, the painter's pane left, and ES kept
; -----------------------------------------------------------------------------
cp_vid_vxlabel:
    push di
    push es
    CP_ESIMG                    ; ES:DI = the label, in the image: every
    cld                         ; character below is one stosb
    mov di, cp_vvesa_buf + 5    ; past 'Vesa '
    mov cl, [drv_cfg+CFG_VE]
    or cl, cl
    jnz .class
    cmp byte [vid_kind], VID_VESA
    jne .auto
    mov ax, [vid_vxrow + 14]     ; the live cw...
    mov bx, [vid_vxrow + 16]     ; ...ch...
    mov cx, [vx_bpp]            ; ...and depth
    test byte [vx_class], VXC_D15
    jz .put
    dec cx                      ; 15bpp (published as 16)
    jmp short .put
.class:
    mov bl, cl                  ; the class byte, decoded as the driver does
    and bl, VXC_XMASK
    xor bh, bh
    mov al, [cs:bx+vxc_x8tab]
    mov bl, cl
    and bl, VXC_YMASK
    shr bl, 1
    shr bl, 1                   ; (BH is still 0)
    mov bl, [cs:bx+vxc_y8tab]
    xor ah, ah                  ; (driver size pass 2: -4)
    push cx
    mov cl, 3
    shl ax, cl                  ; AX = the width
    shl bx, cl                  ; BX = the height
    pop cx
    and cx, VXC_DMASK           ; CX = the depth field AS a number: 0, 16
    jnz .dp                     ; (VXC_D16 - 16 bits) or 32 (VXC_D15)
    mov cl, 8
.dp:
    cmp cl, VXC_D15
    jne .put
    mov cl, 15
%if VXC_D16 != 16 || VXC_D15 != 32 || VXC_DMASK != VXC_D16 | VXC_D15
  %error "cp_vid_vxlabel reads VXC_D16 as the number 16 and VXC_D15 as 32"
%endif
.put:
    call .decx                  ; W
    mov ax, bx
    call .decx                  ; H
    mov ax, cx
    call .dec                   ; B
    jmp short .end
.auto:
    mov ax, 'au'
    stosw
    mov ax, 'to'
    stosw
.end:                           ; ...padded with spaces to the LONGEST label,
    mov al, ' '                 ; so a shorter one erases the longer one it
.pad:                           ; replaces on the row (the run draws its
    cmp di, cp_vvesa_buf + 16   ; ground under a space; it draws nothing
    jae .nul                    ; past its NUL)
    stosb
    jmp short .pad
.nul:
    mov al, 0
    stosb
    pop es
    pop di
    ret
; .decx - .dec and then the 'x'
.decx:
    call .dec
    mov al, 'x'
    stosb
    ret
; .dec - AX in decimal at ES:DI, no leading zeros; DI past it
.dec:
    push bx
    push cx
    push dx
    mov bx, 10
    xor cx, cx
.d:
    xor dx, dx
    div bx
    push dx
    inc cx
    or ax, ax
    jnz .d
.e:
    pop ax
    add al, '0'
    stosb                       ; ES:DI, the image (cp_vid_vxlabel's head)
    loop .e
    pop dx
    pop cx
    pop bx
    ret

; -----------------------------------------------------------------------------
; cp_vid_vxcall - a verb to VESA.DRV: AL = VXV_*, CL = a class byte
; out: the verb's (VXV_NEXT: CL, DL/DH/CH; CF); CF = 1 when the image is not
;      loaded
; -----------------------------------------------------------------------------
cp_vid_vxcall:
    push bx
    push bp
    mov bx, vesa_row
    cmp word [bx+DRVR_SEG], 1   ; CF = 1: no image (a segment is never 0
    jb .no                      ; once loaded) - one tail, driver size pass 2
    mov bp, [bx+DRVR_ENT]
    CPXC drv_call
.no:
    pop bp
    pop bx
    ret

; -----------------------------------------------------------------------------
; cp_vx_mig - the VE byte moved onto the depth the driver RUNS for it (SPEC.md
;             120.28.3): a class the card does not offer, whose depth twin
;             (D16 <-> D15, the same size) it does, is vx_find's fallback -
;             so the byte is rewritten to the twin once, and owed (31.8)
; in:  nothing. out: nothing; every register kept (kentm_bp)
;
; A SYSTEM.CFG saved before VXC_D15 names a 15bpp-only card's 800x600 as D16;
; the driver runs the 15bpp record and publishes ITS class, and the four
; readers of the byte - Set Primary's greying and the compact label here, the
; wide page's tick and its `startup' mark - compared the two and never
; matched. One rewrite where the panel opens (and where Load attaches the
; driver) makes them agree, instead of a twin test in each. An 8bpp or Auto
; byte has no twin (its XOR with a class is never VXC_DMASK alone)
; -----------------------------------------------------------------------------
cp_vx_mig:
    call kentm_bp               ; (VXV_INFO spends SI and DI)
    xor bx, bx                  ; BL = the record, BH = VXC_DMASK: twin seen
.r:
    mov cl, bl
    mov al, VXV_INFO
    call cp_vid_vxcall          ; CL = record BL's class; CF = 1 past the
    jc .end                     ; last, or no image
    inc bx
    xor cl, [drv_cfg+CFG_VE]
    jz .out                     ; the byte's own class is offered: kept
    cmp cl, VXC_DMASK
    jne .r
    mov bh, cl                  ; ...its depth twin is
    jmp short .r
.end:
    or bh, bh
    jz .out
    xor [drv_cfg+CFG_VE], bh
    call cp_wdset
.out:
    jmp kretm_bp
%endif

%ifdef KERN_BIG
; -----------------------------------------------------------------------------
; cp_vid_msel - which of the three desktop radios is on (module internal)
; in:  nothing
; out: AL = 0 Single, 1 Right, 2 Below
; clobbers: AL, flags
;
; DERIVED from SPEC.md 39.19's two bytes every time it is asked - there is no
; page-local copy of the choice, the way the Scheduler page has none of the
; scheduler mode. A page that kept one would be a second opinion about a
; setting the kernel already holds.
; -----------------------------------------------------------------------------
cp_vid_msel:
    mov al, [vid_dmode]
    or al, al
    jz .out                     ; Single: no layout, and radio 0
    mov al, [vid_dlay]
    inc al
.out:
    ret

; -----------------------------------------------------------------------------
; cp_vid_mode - the desktop row: Single / Right / Below (SPEC.md 31.1.4)
; in:  DI = pane left, BP = pane top; gfx lock held
; out: nothing (all registers preserved; leaves [gfx_color] = CBLACK)
;
; Drawn only where there is a choice - see the strings above. cp_vid_rows'
; label-before-glyph order, for its reason: both want AX, and os88ui_glyph
; fills its own box white first so nothing is left half-erased between the two.
;
; SPEC.md 31.10.3's row label is drawn HERE and not in cp_vid_paint, so that
; the one vid_dual_ok test covers both: a machine that gets no radios cannot
; be left with a heading over nothing.
; -----------------------------------------------------------------------------
cp_vid_mode:
    call kentm_si                ; KENT: push ax..si
    CPXK vid_dual_ok
    jc .done

    call cp_blbl                ; --- the row's label (SPEC.md 31.10.3).
                                ; No erase: cp_page has already whitened
    dw cp_s_vdesk, CP_PMX, CPV_MLY
                                ; the pane and nothing else ever draws
                                ; here - the caption below is constant
                                ; too, so this page has no state line

    call cp_vid_msel
    mov bh, al                  ; BH = the radio that is on
    xor bl, bl                  ; BL = the radio being drawn
.r:
    mov al, bl                  ; --- SI = this radio's name, BEFORE AX becomes
    CPSTAGEN cp_vmodnam         ; the x offset: both want it (BL <= 2)

    mov al, bl                  ; AX = this radio's x offset within the pane
    mov cl, CPV_MSTEP
    mul cl                      ; mul r/m8: AX = AL * op

    lea cx, [di+CP_PLX]         ; --- the label
    add cx, ax
    lea dx, [bp+CPV_MY + CP_PLDY]
    call cp_brun                ; (it keeps AX: cp_run banks it, and cp_black
                                ; is a store - driver size pass 2, -2)

    lea cx, [di+CP_PGX]         ; --- the glyph. The x offset is SPENT into CX
                                ; before AX becomes the glyph's own argument,
    add cx, ax                  ; which is the same both-want-AX shuffle the
    lea dx, [bp+CPV_MY]         ; label above does one register over
    push bx
    mov ah, bh                  ; AH = the radio that is on
    mov bh, bl                  ; ids 2..4, the Activate button being 1
    add bh, 2
    cmp bl, ah
    call cp_rad
    pop bx
    inc bl
    cmp bl, 3
    jb .r
.done:
    jmp kretm_si
%endif

; -----------------------------------------------------------------------------
; cp_vid_btn - the Activate button, greyed when there is nothing to activate
; in:  DI = pane left, BP = pane top; gfx lock held
; out: nothing (all registers preserved; leaves [gfx_color] = CBLACK)
;
; The frame AND the label take cpf_vidok's pen (SPEC.md 47 rule 2 - grey the
; WHOLE control), so on the two 1bpp adapters the ring comes out dotted and
; the caption a checkerboard rather than both staying solid black. The
; interior is white either way: [gfx_dis] is read by font_ink alone, so a
; white fill between the two pen calls neither carries the flag nor clears it.
; -----------------------------------------------------------------------------
; -----------------------------------------------------------------------------
; The two pages that draw a standard button build their rect in
; os88ui_krect - the ONE kernel scratch, declared in .bss by os88ui.inc for
; the reason its own comment gives (a word in .cold reached through DS is not
; that word). Neither page draws two buttons at once, and neither does anyone
; else on the UI task under the gfx lock.
; -----------------------------------------------------------------------------

; ZF set when the button changes a live mode-6 ink. Both paint and hit
; testing use the resolved pending adapter the radio walk published.
cp_vid_inkok:
%ifdef GFX_VGA
    mov al, [vid_kind]          ; the running adapter, if it is the pending one
    cmp al, [cp_vsel]           ; and a 1bpp one whose foreground is 3D9h's:
    jne cp_vid_inkr             ; the CGA, or an MCGA's mode 11h (39.35.2)
cp_vid_inkal:                   ; AL = a kind: ZF = 1 it takes the ink - the
    cmp al, VID_CGA             ; half the wide face's CPG_INK asks (its own
    je cp_vid_inkr              ; "pending" is CPV_ASEL, not [cp_vsel])
    cmp al, VID_MCGA
cp_vid_inkr:
%else
    cmp byte [vid_kind], VID_CGA
    jne .out
    cmp byte [cp_vsel], VID_CGA
.out:
%endif
    ret

%ifdef GFX_VGA
; cp_vid_inkstep - the ink button's press, for both faces: the next ink,
; applied now and owed to SYSTEM.CFG (SPEC.md 39.35.2). Clobbers AX, SI
cp_vid_inkstep:
    call cp_vid_inkrec
    mov al, [cs:si]
    mov [vid_cgaink], al
    CPXK vid_ink_apply
 %ifdef KERN_BIG
    jmp cp_wdset
 %else
    ret
 %endif

; cpg_ink - CPG_INK (SPEC.md 39.35.2, 135.4): the desktop ink for the wide
; face. in: AL = 0 the caption, 1 step the ink first. out: CF = 1 the running
; adapter takes no ink; CF = 0, SI = the caption, staged (cp_sbuf).
; Clobbers AX
cpg_ink:
    or al, al
    jz .cap
    call cp_vid_inkstep
.cap:
    mov al, [vid_kind]
    call cp_vid_inkal
    stc
    jne cp_vid_inkr             ; (its `ret`)
                                ; ...and FALLS INTO cp_vid_inkcap, whose
                                ; cp_stage answers CF = 0 (vsp1)
; cp_vid_inkcap - SI = the ink button's caption, staged (cp_sbuf); CF = 0, as
; cp_stage leaves it (its last flag write is `or al, al`). Clobbers AX. Both
; faces' caption: cp_vid_btn's and CPG_INK's (-6, size pass vsp1)
cp_vid_inkcap:
    call cp_vid_inkrec
    inc si                      ; past the record's next-ink byte
    jmp cp_stage
%endif

; SI -> {next RGBI, button caption}. Only valid, visible inks reach the UI.
cp_vid_inkrec:
    mov al, [vid_cgaink]
    cbw
    shl ax, 1
    xchg ax, si
    mov si, [cs:si + cp_inktab]
    ret

cp_vid_btn:
    call kentm_bp

    CPKRECT CPV_BTNX, CPV_BTNY, CPV_BTNX + CPV_BTNW - 1, CPV_BTNY + CPV_BTNH - 1 ; BX = os88ui_krect, kept to cp_bemit below

    call cp_vid_inkok
    jne .adapter
%ifdef GFX_VGA
    call cp_vid_inkcap
%else
    call cp_vid_inkrec
    inc si
    call cp_stage
%endif
    mov di, OS88UI_FILL
    jmp short .button
.adapter:
    call cpf_vidok              ; CF = 1 when there is nothing to activate
    mov di, OS88UI_FILL         ; the pane behind it is not white
    adc di, 0                   ; ...| OS88UI_DIS (1): SPEC.md 47 rule 1, the
                                ; frame AND the label dither together, which
                                ; is one flag now
    CPSTAGE cp_s_vact
.button:
%ifdef KERN_BIG
    mov al, 1                   ; ...and pressed if it is being held; DIS
%endif                          ; outranks DOWN inside os88ui_btn
    jmp cp_btdn

%ifdef KERN_BIG
; -----------------------------------------------------------------------------
; cp_vid_fcok - is Force Color available here? (SPEC.md 31.10.4, module
;               internal)
; out: CF = 0 yes, CF = 1 greyed - there is no VGA in this machine
; clobbers: nothing (flags)
;
; SPEC.md 47 rule 1's one predicate: the label's pen, the glyph's DIS and the
; click's refusal all read it. [vid_avail] is a fact fixed at boot (39.11.1).
; A VESA desktop is NOT greyed (SPEC.md 120.15): the box sets the BIOS's
; record, which the return to mode 12h, text and DOS read, and its live DAC
; load is put right by cp_vgc_tog
; -----------------------------------------------------------------------------
cp_vid_fcok:
    test byte [vid_avail], VID_A_VGA    ; (TEST clears CF)
    jnz .r
    stc                                 ; no VGA: greyed
.r:
    ret

; -----------------------------------------------------------------------------
; cp_vid_fc - Force Color's GLYPH (its label is cp_vid_paint's, so a press
;             edge redraws the box and not the words - the Date/Time split)
; in:  DI = pane left, BP = pane top; gfx lock held
; out: nothing (all registers preserved)
; -----------------------------------------------------------------------------
cp_vid_fc:
    call kentm_si
    lea cx, [di+CPV_FCX]
    lea dx, [bp+CPV_FCY]
    mov bh, 5                   ; id 5: rows 0, Set Primary 1, desktop 2..4
    call cp_vid_fcok            ; CF = greyed...
    mov ax, OS88UI_GCHECK
    adc ah, 0                   ; ...is AH = OS88UI_DIS (1) or 0
    test byte [drv_cfg+CFG_VGC], CFG_VGCB
    call cp_gnz                 ; ticked when the bit is set (SPEC.md 39.28)
    jmp kretm_si
%endif

; -----------------------------------------------------------------------------
; cp_vid_paint - the Display page
; in:  DI = pane left, BP = pane top; gfx lock held; entry pen is CWHITE
; out: nothing
; clobbers: nothing (flags only)
;
; The caption is drawn INLINE here, and had a routine of its own until the
; string it chose between went (SPEC.md 31.10.3). It is one constant line on
; ground cp_page has already whitened, so it needs no erase, no predicate and
; no redraw when the selection moves - which is what a routine reached from
; the click path exists for.
; -----------------------------------------------------------------------------
cp_vid_paint:


    call cp_vid_rows
%ifdef KERN_BIG
    call cp_vid_fcok            ; Force Color's label, in the pen its
    call cp_pencf               ; predicate gives it (SPEC.md 31.10.4, 47
    call cp_lbl                 ; rule 2) - lettered here and not by the
    dw cp_s_vfc, CPV_FCLX, CPV_FCY + CP_PLDY    ; glyph's painter
    call cp_penlive
    call cp_vid_ctls            ; Activate, Force Color and the arrangement
%else                           ; radios
    call cp_vid_btn
%endif

%ifdef KERN_BIG
    call cp_pc1_probe
    jc .caption
    call cp_blbl
    dw cp_s_p150, CPV_P1X0 + 18, CPV_CAPY
    call cp_blbl
    dw cp_s_p160, CPV_P1X1 + 18, CPV_CAPY
    ret                         ; (was a jmp to the ret below: -1, vsp1)
.caption:
%endif
    call cp_blbl                ; ...and the caption, LAST on the page as it
                                ; is on every other one
    dw cp_s_vcap, CP_PMX, CPV_CAPY
    ret

%ifdef KERN_BIG
%include "pc1video.inc"
    PC1_VIDEO cp_pc1

; Only the glyph cells are redrawn on a press/release or choice change.
cp_pc1_glyphs:
    call kentm_si
    call cp_pc1_probe
    jc .out
    lea cx, [di+CPV_P1X0]
    lea dx, [bp+CPV_P1Y]
    mov bh, 6
    cmp byte [drv_cfg+CFG_PC1], 60  ; 50 Hz is ON unless the override says
    mov ax, OS88UI_GRADIO       ; 60 - no override is the documented BIOS
    call cp_gnz                 ; default - so it is the radio set on NZ
    lea cx, [di+CPV_P1X1]
    lea dx, [bp+CPV_P1Y]
    mov bh, 7
    cmp byte [drv_cfg+CFG_PC1], 60
    call cp_rad
.out:
    jmp kretm_si
%endif

; -----------------------------------------------------------------------------
; cp_vid_set - SPEC.md 31.10's Activate: put the desktop on adapter AL
; in:  AL = a VID_* kind; CL = the VESA class (VID_EXT, AL = VID_VESA only)
; out: CF = 1 refused (the adapter went away); CF = 0 switched and every
;      window owed its repaint (cp_repost). Clobbers AX
;
; The Display page's Activate button and the wide face's CPG_VIDSET
; (SPEC.md 135.4) are this one body: the VESA row has the driver choose the
; class asked for first (SPEC.md 120.6), and a display already on the VBE
; leaves and comes back, because vid_switch onto the kind it is on is a no-op.
; kern_big's: kern_small's button keeps the three lines inline
; -----------------------------------------------------------------------------
%ifdef KERN_BIG
cp_vid_set:
%ifdef VID_EXT
    cmp al, VID_VESA
    jne .sw
    push ax
    mov al, VXV_PICK
    call cp_vid_vxcall
    cmp byte [vid_kind], VID_VESA
    jne .swp
    mov al, VID_VGA
    CPXF vid_switch
.swp:
    pop ax
.sw:
%endif
    CPXF vid_switch             ; IN THIS IMAGE (KSW_SECT, kernel.asm)
    jc .r                       ; refused: the adapter went away under us
    call cp_repost
.r:
    ret

; cp_vgc_tog - Force Color's tick toggled (SPEC.md 31.10.4, 39.28) and owed to
; SYSTEM.CFG: a tick applies now, an un-tick at the next start. The page's box
; and CPG_VGC (SPEC.md 135.4) alike. Clobbers the flags
cp_vgc_tog:
    xor byte [drv_cfg+CFG_VGC], CFG_VGCB ; (a bit of 'VM's mode byte, F1)
    test byte [drv_cfg+CFG_VGC], CFG_VGCB
    call cp_wdset               ; remembered on close (SPEC.md 31.8) - the
    jz .r                       ; door writes no flags, so ZF is the test's: an
    call cp_vgc_force           ; UN-tick waits for the next start (39.28)
%ifdef VID_EXT
    cmp byte [vid_kind], VID_VESA       ; ...which loaded DAC 0..63, the 8bpp
    jne .r                              ; desktop's palette: the driver puts
    mov al, VXV_DAC16                   ; its sixteen back (120.15; 16bpp has
    call cp_vid_vxcall                  ; no DAC in its path - a no-op there)
%endif
.r:
    ret
%endif

; -----------------------------------------------------------------------------
; cp_vid_click - a click inside the Display page
;
; in:  DI = pane left, BP = pane top, CX = pane-relative x, DX = pane-relative
;      y; gfx lock held by the caller
; out: nothing
; clobbers: nothing (flags only)
;
; X MATTERS HERE, unlike every other page in the panel: the radio bands run
; the pane's whole width as usual, but the button is a rect and a click to
; the right of it is not a press. The button's band is tested first because
; it sits below the rows and the two are contiguous.
;
; NOTHING IS REDRAWN AFTER A SUCCESSFUL SWITCH, and that is load-bearing
; rather than an economy: vid_switch changes the geometry and re-fits every
; window (SPEC.md 39.11.2), so DI/BP - this window's content origin, computed
; before the call - now describe a rectangle that may not exist. [cp_dirty]
; hands the whole screen to ui_task's step 3, which repaints it outside the
; lock (SPEC.md 13/31.2), and that is the only correct redraw here.
; -----------------------------------------------------------------------------
cp_vid_click:
%ifdef KERN_BIG
    cmp dx, CPV_P1Y - 2
    jl .normal
    cmp dx, CPV_P1Y + CP_GW - 1
    jg .normal
    cmp dx, CPV_MB2             ; the desktop row's band reaches CPV_MB2, and
    jg .p1                      ; where that row is drawn the overlap is ITS
    CPXK vid_dual_ok
    jnc .normal
.p1:
    call cp_pc1_probe
    jc .normal
    cmp cx, CP_PGX
    jl .pdone
    cmp cx, CP_PRGT
    jg .pdone
    mov al, 6
    cmp cx, CPV_P1HIT
    jl .pid
    inc al
.pid:
    call cp_ctl
    jc .pdone
    cmp al, 6
    mov al, 50
    je .papply
    mov al, 60
.papply:
    call cp_pc1_apply           ; ALWAYS: 65h is write-only, so the dot shown
    jc .pdone                   ; is not proof of the hardware (a resume, or a
    cmp al, [drv_cfg+CFG_PC1]   ; utility run since) - and re-clicking it is
    je .pdone                   ; how the user puts it back (SPEC.md 31.10.5)
    mov [drv_cfg+CFG_PC1], al
    call cp_wdset
    call cp_pc1_glyphs
.pdone:                         ; NO BANK: cp_item_click's is the page's
    ret
.normal:
%endif
    cmp dx, CPV_BB1             ; --- the Activate button ---
    jl .rows
    cmp dx, CPV_BB2
    jg .mode                    ; ...and BELOW it is the desktop row now, not
                                ; the bottom of the page
    cmp cx, CPV_BTNX
    jl .done
    cmp cx, CPV_BTNX + CPV_BTNW - 1
%ifdef KERN_BIG
    jg .fc                      ; ...and to its right, Force Color (31.10.4)
%else
    jg .done
%endif
    call cp_vid_inkok
    jne .adapter
%ifdef KERN_BIG
    mov al, 1                   ; this is the same real button, firing on release
    call cp_ctl
    jc .done
%endif
%ifdef GFX_VGA
    call cp_vid_inkstep         ; the next ink, applied and owed: the body the
                                ; wide face's CPG_INK shares (39.35.2)
%else
    call cp_vid_inkrec
    mov al, [cs:si]
    mov [vid_cgaink], al
    CPXK vid_ink_apply
%endif
    jmp cp_vid_btn              ; only the button caption changed in VRAM
.adapter:
    call cpf_vidok              ; greyed: the dot is already on the running
    jc .done                    ; adapter, so a refused press says nothing
                                ; more (SPEC.md 47 rule 5)
%ifdef KERN_BIG
    mov al, 1                   ; the Activate button
    call cp_ctl
    jc .done
%endif
    mov al, [cp_vsel]
%ifdef KERN_BIG
%ifdef VID_EXT
    mov cl, [drv_cfg+CFG_VE]    ; the VESA row's class (SPEC.md 120.6)
%endif
    jmp cp_vid_set              ; ...and remembered on close (SPEC.md 31.8):
                                ; the whole screen is a new shape, and the
                                ; wide face's CPG_VIDSET is this same body
%else
    CPXF vid_switch             ; IN THIS IMAGE (KSW_SECT, kernel.asm)
    jc .done                    ; refused: the adapter went away under us
    jmp cp_repost               ; ...remembered on close (SPEC.md 31.8)
%endif
                                ; (the radio rows sit between: .done is
                                ; theirs, and in SHORT reach of every
                                ; refusal above and of the desktop row below
                                ; since kernel size pass 10 put them here -
                                ; where .rows had been a relaxed jcc's five
                                ; bytes away and .done a near jump's three)
.rows:                          ; --- the radio rows ---
    cmp dx, CPV_B0Y1
    jl .done
    cmp dx, CPV_B2Y2
    jg .done
    mov ax, dx                  ; AH = 0: the band check above bounds this
    sub ax, CPV_B0Y1
    mov cl, CPV_ROWH
    div cl                      ; AL = slot, AH = the remainder
    call cp_vid_slot
    jc .done                    ; a band with no row under it
%ifdef KERN_BIG
    push ax                     ; ...and the row SELECTS, which keeps the press
    xor al, al                  ; (SPEC.md 13.6): id 0, so the drag and the
    call cp_ctl                 ; release find it and return instead of moving
    pop ax                      ; the dot to whatever the pointer crossed on
    jc .done                    ; its way off the button (SPEC.md 13.8.3)
%endif
    cmp al, [cp_vsel]
%ifdef VID_EXT
    je .same                    ; already the pending choice: the VESA row
%else                           ; CYCLES its class (SPEC.md 120.6), any other
    je .done                    ; draws nothing
%endif
    mov [cp_vsel], al
    call cp_vid_dots            ; the dots - and NOT the labels beside them,
                                ; which did not change (driver size pass 2)
    call cp_vid_btn             ; ...and the button, which may have just
                                ; un-greyed. The caption follows nothing now
                                ; (SPEC.md 31.10.3), so it is not redrawn
.done:                          ; NO BANK: cp_item_click's is the page's
    ret                         ; (driver size pass 2)
%ifdef VID_EXT
.same:
    cmp al, VID_VESA
    jne .done
    mov cl, [drv_cfg+CFG_VE]    ; the next offered class after this one, Auto
    mov al, VXV_NEXT            ; after the last (the driver's walk)
    call cp_vid_vxcall
    jc .done                    ; no image: nothing to walk
    mov [drv_cfg+CFG_VE], cl
    call cp_wdset               ; remembered on close (SPEC.md 31.8)
    call cp_vid_rows            ; the label...
    jmp cp_vid_btn              ; ...and the button, live when the class is
                                ; not the one running
%endif
%ifdef KERN_BIG
.fc:                            ; --- Force Color (SPEC.md 31.10.4, 39.28) ---
    cmp cx, CPV_FCB
    jl .done                    ; the gap between the button and the box
    call cp_vid_fcok
    jc .done                    ; greyed: no VGA, and the press says nothing
    mov al, 5
    call cp_ctl                 ; ...and it fires on the RELEASE (13.8.3)
    jc .done
    call cp_vgc_tog             ; the bit, owed, and applied (below)
    jmp cp_vid_fc
%endif
.mode:                          ; --- the desktop row (SPEC.md 31.1.4) ---
%ifdef KERN_BIG
    cmp dx, CPV_MB1
    jl .done
    cmp dx, CPV_MB2
    jg .done
    CPXK vid_dual_ok
    jc .done                    ; not drawn on this machine, so not clickable
    mov ax, cx                  ; AH = 0: cx is pane-relative and CP_PRGT is
    sub ax, CP_PGX              ; 221, so this cannot carry
    jl .done
    mov cl, CPV_MSTEP
    div cl
    cmp al, 3
    jae .done
    mov ah, al                  ; ...and is it the one already on?
%ifdef KERN_BIG
    add al, 2                   ; ids 2..4, the Activate button being 1
    call cp_ctl
    jc .done
%endif
    call cp_vid_msel            ; (AL its answer: no `sub al, 2` owed)
    cmp al, ah
    je .done                    ; draw nothing, exactly like the rows above
    mov al, ah
    jmp cp_vid_arr              ; NOTHING IS REDRAWN after it (below)
%else
    ret
%endif

%ifdef VID_EXT
; -----------------------------------------------------------------------------
; cp_vx_rearr - the arrangement AGAIN, after VID_A_VESA has changed under an
;               extended Hercules primary (SPEC.md 120.22): vid_disp_other
;               answers the packed display while the bit is lit and mode 12h
;               when it is not, so the Drivers page's tick and untick re-run
;               the Extend arm that placed display 1. Nothing on one display,
;               and nothing on a VESA primary (E2: its other is the Hercules
;               whatever the bit says). in: gfx lock held (a page click);
;               out: AX clobbered, everything else kept
; cp_vidsw_e - CPE_VIDSW: AL = a VID_* kind is vid_switch, ending in its own
;               retf; AL = 0FFh is SINGLE, for a wake whose packed DISPLAY 1
;               did not come back (hbm_vxoff, HIBER.DRV: 120.22)
; -----------------------------------------------------------------------------
cp_vidsw_e:
    cmp al, 0FFh
    jne vid_switch
    xor al, al                  ; Single: [vid_dmode] 0, the other card darked,
    call cp_vid_arr             ; EXTD.DRV dropped - the settings file is not
    retf                        ; touched
cp_vx_rearr:
    cmp byte [vid_ndisp], 1
    jbe .out
    cmp byte [vid_kind], VID_HERC
    jne .out
    call kentm_bp               ; (AX banked too, which nobody minds: -6, vsp1)
    CPXK cur_unlazy             ; the arrow may be on display 1, banked in its
                                ; renderer's save-under: put back first
    mov al, [vid_dlay]          ; the arrangement as it is - Right or Below
    inc ax                      ; (cp_vid_arr's 1 or 2)
    call cp_vid_arr
    jmp kretm_bp
.out:
    ret
%endif

%ifdef KERN_BIG
; -----------------------------------------------------------------------------
; cp_vid_arr - put the desktop in arrangement AL (0 Single, 1 Right, 2 Below):
;              the desktop line's click body, and the wide Display page's
;              CPG_VIDARR (SPEC.md 31.10.2, 135.9.5)
; out: CF = 1 EXTD.DRV refused (the panel's load line toasted); clobbers
;      AX and whatever vid_disp_init / wm_refit spend - every caller is
;      inside a KENT frame
; -----------------------------------------------------------------------------
cp_vid_arr:
    or al, al                   ; SPEC.md 39.19's two bytes, from the three
    jz .msing                   ; arrangements: Single has no layout (AL = 0
    dec ax                      ; is Single's mode byte too). AL >= 1, so no
    mov [vid_dlay], al          ; borrow reaches AH
    mov al, 1
.msing:
    mov [vid_dmode], al
    ; ...and it takes effect NOW, with only the record of it waiting for the
    ; close (SPEC.md 31.8). NOTHING IS REDRAWN, for the Activate button's
    ; reason: vid_disp_init moves the desktop and re-fits every window, so
    ; the caller's origin may describe a rectangle that no longer exists.
    call cxf_sync               ; Extend: EXTD.DRV FIRST (SPEC.md 39.19.6)
    jc .mref                    ; refused, and [vid_dmode] is Single again
    call vid_disp_init           ; (vid_disp_relayout's three, written out:
    call wm_rowcalc              ; it was a resident far body this image
    call wm_refit                ; alone called - kernel size pass 13; the
                                 ; first and last are this image's own now)
    call cxf_sync               ; Single: the image goes AFTER the collapse
    call cp_repost              ; ...and SAY SO once (SPEC.md 13.13)
    clc
    ret
.mref:                          ; EXTD.DRV refused (SPEC.md 39.19.6): the
                                ; panel's own load string - put the system
    push si                     ; disk in. The radio still reads Single,
                                ; [vid_dmode] having been put back, and
                                ; nothing moved.
                                ; **NOT CPSTAGE**: cp_s_noload is RESIDENT -
    mov si, cp_s_noload         ; cp_open_x's refusal letters it with no image
                                ; loaded, and disk.inc stamps its drive at the
                                ; mount - so it is DS's, and cp_stage reads
                                ; [cs:si], THIS IMAGE at that offset. The
                                ; first build did exactly that and toasted an
                                ; empty string; tests/extdmod.py's arm B is
                                ; what saw it
    call cp_toast
    pop si
    stc
    ret
%endif


; =============================================================================
; Date/Time page (SPEC.md 31.5) - the editor for the system clock of
; SPEC.md 37, and what a click on the menu bar clock opens (SPEC.md 12.1).
;
; Two rows of fields - the date above, the time below - one of which is
; selected, plus a '+' / '-' button pair that steps the selected field. The
; page keeps exactly one byte of state (cp_tsel, which field is selected):
; the values themselves are always read live through clk_fld_str, so the
; page can no more disagree with the clock than the Scheduler page can with
; [sch_coop]. Nothing here knows what a month is - clk_fld_adj owns the
; ranges, the wrap and the day clamp - and nothing here calls BIOS: writing
; the hardware RTC is cp_flush_close_x's job at the panel's close, off the
; [clk_dirty] flag (SPEC.md 37.94).
;
; Those two are at the BOTTOM of this page's code since SPEC.md 37.93: still
; SPEC.md 37's routines with SPEC.md 37's names, but assembled into this
; image because this page is the only thing that has ever called them.
; =============================================================================

; -----------------------------------------------------------------------------
; cp_time_paint - the Date/Time page (page contract of SPEC.md 31.1)
; in:  DI = pane left, BP = pane top; gfx lock held; entry pen is CWHITE
; out: nothing
; clobbers: nothing (flags only)
; -----------------------------------------------------------------------------
cp_time_paint:

    mov al, 1                   ; the page draw: everything (SPEC.md 31.5.1)
    call cp_time_rows           ; both field rows, from the live clock

%ifndef KERN_BIG
    mov al, 0                   ; the '+' button...
    call cp_timebtn
    mov al, 1                   ; ...and the '-' button
    call cp_timebtn
%endif

    call cp_blbl                ; the two option labels; their glyphs are
                                ; drawn by cp_timechk, which is also the
    dw cp_s_t12, CP_PLX, CPT_O0Y + CP_PLDY
                                ; redraw path when one is toggled
    call cp_lbl
    dw cp_s_tsec, CP_PLX, CPT_O1Y + CP_PLDY
%ifdef KERN_BIG
    call cp_time_ctls           ; the checks, and the '+' and '-' buttons
%else
    call cp_timechk
%endif

    call cp_black
%ifdef OS88_RTC                 ; the caption: read live from the probe's
                                ; verdict (SPEC.md 37.90) - informative only,
                                ; since editing works either way. TWO RUNS,
    CPSTAGE cp_s_thw            ; 'Hardware clock: ' and then the rung's name
    mov cx, CP_PMX              ; on the same 8px grid - the same cells as one
    mov dx, CPT_CAP2Y           ; string and the prefix stored once, not five
    call cp_runp                ; times. CX/DX come back absolute
    mov al, [clk_tier]          ; INDEXED BY THE RUNG ALONE: clk_probe stores
                                ; CLK_T_NONE (0, cp_rtcnam's first row) before
                                ; it walks and the rung only on the path that
    CPSTAGEN cp_rtcnam          ; sets [clk_rtc], so the two bytes cannot
    add cx, CPT_HWN * 8         ; disagree
    jmp cp_run
%else                           ; kern_small: no rung is assembled at all
    CPSTAGE cp_s_tnrt           ; (SPEC.md 37.0.1), so clk_probe can only answer
    mov cx, CP_PMX              ; CF = 1 and [clk_tier] is CLK_T_NONE for ever
    mov dx, CPT_CAP2Y
    jmp cp_runp
%endif

; -----------------------------------------------------------------------------
; cp_time_click - a click inside the Date/Time page
;
; in:  DI = pane left, BP = pane top, CX = pane-relative x, DX = pane-
;      relative y; gfx lock held by the caller
; out: nothing
; clobbers: nothing (flags only)
;
; Comparisons SIGNED throughout (SPEC.md 31.2). Tested in THIS ORDER,
; because the option rows own the full pane width while the buttons own
; only their column: the two option bands first, then the button column,
; then the field bands. A step goes through clk_fld_adj, which also posts
; [clk_dirty] and [clk_barq] - so the hardware RTC is written at the panel's
; close (cp_flush_close_x, SPEC.md 37.94), never from here.
; -----------------------------------------------------------------------------
cp_time_click:
    cmp dx, CPT_OB0Y1
    jge .opt                    ; below the buttons: the option rows

    cmp cx, CPT_BX
    jge .btn

    call cp_time_pick           ; --- the field rows: which field? ---
    jc .donej
%ifdef KERN_BIG
    push ax                     ; the field SELECTS, so it keeps the press and
    xor al, al                  ; reports nothing: id 0 (SPEC.md 13.6/13.8.3).
    call cp_ctl                 ; Without it a slide across these rows with '+'
    pop ax                      ; held re-lettered both clock rows per mouse
    jc .donej                   ; packet - PERFORMANCE.md's input overrun
%endif
    cmp al, [cp_tsel]
    je .donej                   ; already selected: change nothing

    ; --- TWO FIELDS CHANGE, SO TWO FIELDS ARE DRAWN (SPEC.md 31.5.3) --------
    ; This used to be `cp_time_rows(1)`, whose first act is to erase the whole
    ; date-and-time band white - so moving the caret one field along blanked
    ; both rows and re-lettered all six fields to take one black box off one of
    ; them. cp_time_fld draws an unselected field's box in the GROUND now, so
    ; the field that lost the caret clears it by drawing its replacement.
    ;
    ; [cp_tsel] MOVES FIRST, because cp_time_fld reads it to decide which way
    ; round a field goes: the old field then tests as plain and gets the white
    ; box, which is exactly what is wanted.
    mov ah, [cp_tsel]           ; AH = the field the caret is LEAVING
    mov [cp_tsel], al
    mov byte [cp_tfull], CPT_FBOX
    mov al, ah
    call cp_time_fld            ; the field that loses the box...
    mov al, [cp_tsel]
    call cp_time_fld            ; ...and the one that gains it
    mov byte [cp_tfull], 0
.donej:                         ; ...and the four refusals around it
    ret

.btn:                           ; --- the button column ---
    cmp cx, CPT_BX + CPT_BW - 1
    jg .donej
    mov bl, 1                   ; the '+' band
    cmp dx, CPT_BUY
    jl .done
    cmp dx, CPT_BUY + CPT_BH - 1
    jle .step
    mov bl, 0xFF                ; the '-' band
    cmp dx, CPT_BDY
    jl .done
    cmp dx, CPT_BDY + CPT_BH - 1
    jg .done
.step:
%ifdef KERN_BIG
    mov al, 11                  ; '+' is 5 and '-' is 6; BL carries which (1 or
    sub al, bl                  ; -1) and is what the action below reads: 10
    shr al, 1                   ; or 12, halved (driver size pass 2: -3)
    call cp_ctl
    jc .done
%endif
    mov al, [cp_tsel]
    call clk_fld_adj            ; in AL = field, BL = +1/-1 (SPEC.md 37).
                                ; NEAR since SPEC.md 37.93: it is in this image
    call cp_wdset               ; ...and the panel is dirty (SPEC.md 31.8), which
                                ; is what makes cpf_cp_flush_close load this
                                ; module on the way out. WITHOUT IT a clock-only
                                ; edit - arrows and nothing else - hits that
                                ; thunk's [cp_wdirty] early-out and the RTC is
                                ; never written (SPEC.md 37.94). clk_fld_adj's
                                ; own [clk_dirty] still says whether the clock
                                ; is owed; this says the panel is.
    xor al, al                  ; a +/- step changes DIGITS and not the layout
    jmp cp_time_rows

.opt:                           ; --- the two display options (SPEC.md 37) ---
    cmp dx, CPT_OB1Y2
    jg .done                    ; below the last band: nothing
    cmp dx, CPT_OB0Y2
    jg .osec

%ifdef KERN_BIG
    mov al, 7                   ; the 12-hour check
    call cp_ctl
    jc .done
%endif
    xor byte [clk_h12], 1       ; row 0: 12-hour clock. The hour field reads
                                ; differently now (the xor's ZF is the new
    jnz .oredraw                ; flag's), and the meridiem field
                                ; comes or goes with it - so if it was the
    cmp byte [cp_tsel], 6       ; selected one and just went away, the
    jb .oredraw                 ; selection has to come back inside the table
    mov byte [cp_tsel], 0
    jmp .oredraw
.osec:
%ifdef KERN_BIG
    mov al, 8                   ; the seconds check
    call cp_ctl
    jc .done
%endif
    xor byte [clk_secs], 1      ; row 1: seconds in the menu bar
.oredraw:
    call cp_wdset               ; both remembered on close (31.8)
    mov byte [clk_barq], 1      ; the bar's text (and width) changed: ui_task
                                ; redraws it in this same pass (SPEC.md 37).
                                ; NOT [cp_dirty] - a whole-desktop repaint to
                                ; fix a flicker would be a worse flash
    call cp_timechk             ; the glyph...
    mov al, 1                   ; 12/24 changes the FIELD COUNT, so the band
    jmp cp_time_rows            ; ...and the rows it just re-formatted

.done:                          ; (no register is banked: cp_item_click's
    ret                         ; bank is the page's - driver size pass 2)

; -----------------------------------------------------------------------------
; cp_tick_x - the once-a-second live refresh (far body of the cp_tick_x shim)
;
; in:  nothing; the gfx lock is held by ui_task (SPEC.md 13 step 4)
; out: nothing
; clobbers: nothing (flags only)
;
; Every guard here is the SPEC.md 14 background-drawing contract, checked
; under the lock the caller already holds: the page must be the selected
; one, a Control Panel instance must be live, its window visible, and
; nothing may be on top of it. Only then is the origin re-derived from the
; live window rect and the two rows redrawn in place.
; -----------------------------------------------------------------------------
modc_e_tick:                    ; CPE_TICK, entered FAR (see kretf_bp)
%ifdef KERN_BIG
    CPWF CWV_TICK
%endif
cp_tick_x:
    call kentm_bp                ; KENT: push ax..bp
%ifdef KERN_BIG
    mov al, [cp_sel]            ; A DRIVER'S LIVE PAGE (SPEC.md 31.9.4)
    cmp al, CP_ITEMS
    jb .clock
    test byte [ui_lastt], 1     ; on every SECOND system tick, ~9 Hz: the
    jnz .out                    ; resident gate passes all 18.2 of them (the
                                ; parity there was 7 more bytes, and kern_emu's
                                ; rung had 16 left), and an odd one ends here
    call cp_dtick               ; its DSV_CPTICK, asked again under the lock:
    jc .out                     ; the page may have changed since the gate
    CPXC cp_live                ; DI = the panel; CF = 1 it has gone
    jc .out
    mov bx, [di+I_WIN]
    mov bp, wm_clip_set         ; THE PANEL'S CLIP, not wm_obscured's refusal:
    call sd_disp                ; a live view keeps moving under a window that
    jc .out                     ; overlaps it. CF = 1 hidden, or a saver
    call cp_origin
    add di, CP_RX               ; DI = pane left, BP = pane top
    mov ax, DSV_CPTICK
    call cp_drv_ev              ; CX/BX the size, SI the window (cp_drv_sz)
    jmp short .out
.clock:
%endif
    cmp byte [cp_sel], CP_ITIME
    jne .out
    mov al, KIND_CTRL
    KDOOR inst_find_kind                      ; CF = 1: no live Control Panel
    jc .out
    mov bx, [di+I_WIN]
    test byte [bx+W_FLAGS], 2   ; visible?
    jz .out
    mov bp, wm_obscured
%ifdef KERN_BIG
    call sd_disp                ; (kern_small's packed file packs the far
%else                           ; call better: measured +1 for -2 image)
    call KERNEL_SEG:cw_mem_disp
%endif
    jc .out
    call cp_origin
    add di, CP_RX               ; DI = pane left, BP = pane top
    xor al, al                  ; SPEC.md 31.5.1: the tick draws seven opaque
    call cp_time_rows           ; runs and nothing else - no erase, no flash

.out:
    jmp kretf_bp

; -----------------------------------------------------------------------------
; cp_time_rows - redraw both field rows from the live clock
;
; in:  DI = pane left, BP = pane top; caller holds the gfx lock
; out: nothing; DI and BP kept, AX..SI NOT (driver size pass 2): every caller
;      is a page proc, whose bank is cp_item_paint's or cp_item_click's, or
;      cp_tick_x, which banks for itself, and none reads them after; leaves [gfx_color] = CBLACK or CWHITE
;
; Erases the band the rows occupy first (the button column excluded), so
; this is the single redraw path for everything that can change here: a new
; selection, a +/- step, and the once-a-second tick.
; -----------------------------------------------------------------------------
cp_time_rows:

    mov [cp_tfull], al          ; SPEC.md 31.5.1: 0 = the once-a-second tick
    or al, al
    jz .fields                  ; ...which erases nothing and draws no chrome

    mov ax, di
    lea bx, [bp+CPT_DY - 4]
    lea cx, [di+CPT_BX - 4]
    lea dx, [bp+CPT_TY + 11]
    call cp_wfill

    call cp_blbl                ; the time row's two ':' separators (the
                                ; date row's gaps are simply blank)
    dw cp_s_tcol, CPT_FX + 16, CPT_TY
    lea cx, [di+CPT_FX + 40]
    call cp_run
.fields:

    call KERNEL_SEG:cw_clk_snapshot               ; ONE snapshot for all the fields, so the
                                 ; row cannot straddle a second (SPEC.md 37)
    mov ah, 6                   ; active field count: the meridiem exists
    add ah, [clk_h12]           ; only in 12-hour mode (SPEC.md 31.5)
    xor al, al                  ; then every field, the selected one barred
.fld:
    call cp_time_fld
    inc al
    cmp al, ah
    jb .fld

    ret

; The editable fields, {x, w, y, pad} - stride 4, so index -> record is two
; shl-by-1s. The INDEX IS the field number clk_fld_str/clk_fld_adj take
; (SPEC.md 37), which is what keeps this page free of any knowledge of what
; a month or an hour actually is. The LAST entry exists only in 12-hour
; mode: the active count is 6 + [clk_h12], and both the draw loop and the
; hit test take their bound from it.
cp_tflds:
    db CPT_FX,    CPT_MONW, CPT_DY, 0       ; 0 month  'Mmm'
    db CPT_FX+32, CPT_NUMW, CPT_DY, 0       ; 1 day    'DD'
    db CPT_FX+56, CPT_YRW,  CPT_DY, 0       ; 2 year   'YYYY'
    db CPT_FX,    CPT_NUMW, CPT_TY, 0       ; 3 hour   'HH'
    db CPT_FX+24, CPT_NUMW, CPT_TY, 0       ; 4 minute 'MM'
    db CPT_FX+48, CPT_NUMW, CPT_TY, 0       ; 5 second 'SS'
    db CPT_FX+72, CPT_NUMW, CPT_TY, 0       ; 6 AM/PM  - 12-hour mode only
cp_tflds_end:
CPT_NFLD  equ (cp_tflds_end - cp_tflds) / 4

; -----------------------------------------------------------------------------
; cp_time_fld - draw one field, barred if it is the selected one
;
; in:  AL = field index, DI = pane left, BP = pane top; gfx lock held
; out: nothing
; clobbers: nothing (flags only; leaves [gfx_color] = CBLACK or CWHITE)
; -----------------------------------------------------------------------------
cp_time_fld:
    call kentm_si                ; KENT: push ax..si

    mov ah, al                  ; AH = the field index; AL is needed below
    mov bl, al
    mov bh, 0
    shl bx, 1
    shl bx, 1                   ; BX = the record's offset in cp_tflds

    mov cl, [cs:bx+cp_tflds]    ; CX = the field text's screen x
    mov ch, 0
    add cx, di
    mov dl, [cs:bx+cp_tflds+2]  ; DX = its screen y
    mov dh, 0
    add dx, bp

    cmp ah, [cp_tsel]
    jne .plain

    ; --- selected: white text on a black box ---------------------------------
    call cp_black
    cmp byte [cp_tfull], 0
    je .text                    ; SPEC.md 31.5.1: on a tick the box is already
                                ; on the glass and its 2px surround is outside
                                ; the run, so drawing it again would be a
                                ; second write of pixels that did not change
    jmp short .box
.plain:
    mov byte [gfx_color], CWHITE    ; ...and the SAME box in the GROUND, which
    cmp byte [cp_tfull], CPT_FBOX   ; is what takes the black one off a field
    jne .text                       ; that has just been DESELECTED - one write
                                    ; where the whole band used to be erased
                                    ; (SPEC.md 31.5.3). Only in that mode: on a
                                    ; tick there is no box to take off, and on
                                    ; a full draw the band erase has already
                                    ; done it for every field at once
.box:
    push cx
    push dx
    push bx
    push ax                     ; the box math below runs through AX, and AH
                                ; still has to name the field afterwards
    mov si, cx
    lea ax, [si-2]              ; x1 = x - 2
    mov cl, [cs:bx+cp_tflds+1]  ; the field's width
    mov ch, 0
    add cx, si
    inc cx                      ; x2 = x + w + 1
    mov bx, dx
    dec bx                      ; y1 = y - 2
    dec bx
    add dx, 9                   ; y2 = y + 9
    call cp_fill                ; the pen was set by whichever arm arrived here
    pop ax
    pop bx
    pop dx
    pop cx
.text:
    mov bx, (CWHITE << 8) | CBLACK  ; the run's pair, AL = ink and AH = paper:
    cmp ah, [cp_tsel]               ; black on white, or white on the selected
    jne .pair                       ; field's black - decided HERE, in a
    xchg bl, bh                     ; register, where it used to be a word of
.pair:                              ; .text written at the two arms above
    mov al, ah                  ; AL = field index for the formatter
    call clk_fld_str            ; SI = that field's text (SPEC.md 37) - near,
                                ; same image (SPEC.md 37.93)
    ; ...and the field is drawn OPAQUE (SPEC.md 6.1). Every field's text is
    ; exactly its own width - 'Mmm' is CPT_MONW, 'DD' is CPT_NUMW, 'YYYY' is
    ; CPT_YRW - so the run covers its field exactly and IS the erase for it
    ; (SPEC.md 27.2). That is what lets the tick above skip the band fill.
    xchg ax, bx
    call KERNEL_SEG:cw_font_run               ; in SI, CX = x, DX = y

    jmp kretm_si

; -----------------------------------------------------------------------------
; cp_time_pick - hit-test the six field bands
;
; in:  CX = pane-relative x, DX = pane-relative y
; out: CF = 0 and AL = field index on a hit, CF = 1 on a miss
; clobbers: AX
; Bands are generous: x-2..x+w+1 by y-4..y+11, so the gaps between fields
; belong to nobody and a click just misses. A point LEFT or ABOVE a band is
; negative from its edge, which is why the compares are unsigned (31.2).
; -----------------------------------------------------------------------------
cp_time_pick:
    push bx
    push si
    mov bl, 5                   ; the last ACTIVE record, walking DOWN: the
    add bl, [clk_h12]           ; meridiem is only there in 12-hour mode, and
    mov bh, 0                   ; the fields do not overlap, so the order of
    shl bx, 1                   ; the walk is free - and down ends on a borrow
    shl bx, 1                   ; with CF = 1 already, the miss's answer
.scan:
    ; Each band as ONE UNSIGNED compare of the distance from its first column:
    ; a point left of x - 2 wraps to a large number and fails the same test a
    ; point right of x + w + 1 does. x, w and y are bytes under 128 (cbw).
    mov si, cx
    mov al, [cs:bx+cp_tflds]    ; x
    cbw
    sub si, ax
    inc si
    inc si                      ; SI = cx - (x - 2)
    mov al, [cs:bx+cp_tflds+1]  ; w...
    add al, 3                   ; ...and the band, x - 2 .. x + w + 1
    cbw
    cmp si, ax
    ja .next
    mov si, dx
    mov al, [cs:bx+cp_tflds+2]  ; the field's row y
    cbw
    sub si, ax
    add si, 4                   ; SI = dy - (y - 4)...
    cmp si, 4 + 11
    ja .next                    ; ...in y - 4 .. y + 11
    mov ax, bx                  ; hit: index = offset / 4
    shr ax, 1                   ; ...and the shifts write CF = 0: an offset
    shr ax, 1                   ; is a multiple of 4 (driver size pass 2: the
    jmp short .out              ; clc that followed them went)
.next:
    sub bx, 4
    jnc .scan                   ; ...past record 0: CF = 1, not found
.out:
    pop si
    pop bx
    ret

; -----------------------------------------------------------------------------
; cp_timechk - draw both option checkbox glyphs from the live settings
;
; in:  DI = pane left, BP = pane top; gfx lock held
; out: nothing
; clobbers: nothing (flags only; leaves [gfx_color] = CBLACK)
; Both are always drawn and os88ui_glyph white-fills its own box, so this is
; also the redraw path after a toggle.
; -----------------------------------------------------------------------------
cp_timechk:
    call kentm_si                ; KENT: push ax..si
    lea cx, [di+CP_PGX]
    lea dx, [bp+CPT_O0Y]        ; --- row 0: 12-hour clock, id 7 (AH = 0: a
%ifdef KERN_BIG                 ; clock option is never refused)
    mov bh, 7
%endif
    cmp byte [clk_h12], 0
    call cp_chk
    lea dx, [bp+CPT_O1Y]        ; --- row 1: seconds in the menu bar, id 8
%ifdef KERN_BIG
    mov bh, 8
%endif
    cmp byte [clk_secs], 0
    call cp_chk
    jmp kretm_si

; -----------------------------------------------------------------------------
; cp_timebtn - draw one of the two stepper buttons
;
; in:  AL = 0 the '+' button / 1 the '-' button; DI = pane left, BP = pane
;      top; gfx lock held
; out: nothing
; clobbers: nothing (flags only; leaves [gfx_color] = CBLACK)
; -----------------------------------------------------------------------------
cp_timebtn:
    call kentm_bp

    mov si, cp_s_tplus
    mov dx, CPT_BUY
    or al, al
    jz .have
    mov si, cp_s_tminus
    mov dx, CPT_BDY
.have:
    call cp_stage               ; ONE staging, of the one label (driver size
                                ; pass 2: -3, and '-' stages once)
    push ax                     ; AL = 0 '+' / 1 '-', for the id below
    mov ax, CPT_BX
    mov cx, CPT_BX + CPT_BW - 1
    mov bx, CPT_BH - 1
    add bx, dx
    call cp_krect               ; BX = os88ui_krect, kept to cp_bemit below
    pop ax

%ifdef KERN_BIG                 ; always live: a field is always adjustable
    add al, 5                   ; '+' is id 5, '-' is 6
%endif
    jmp cp_btfill

; SPEC.md 37's RTC WRITE HALF, hosted here too (SPEC.md 37.94). A file of its
; own rather than 600 lines of MC146818, MM58167 and RP5C01 in the middle of
; the Control Panel - it carries no `section` of its own precisely so that it
; lands in THIS one, and tools/os88ovlchk.py knows that through its EXTRA map.
%ifdef OS88_RTC                 ; SPEC.md 37.0.1: with no rung on this build
%include "clockw.inc"           ; there is no chip to write to either, and
%endif                          ; this is CTRL.DRV's copy of the write half

; =============================================================================
; SPEC.md 37's FIELD EDITOR, hosted here (SPEC.md 37.93)
;
; clk_fld_str / clk_fld_adj / clk_step are the clock's code and keep the
; clock's prefix - SPEC.md 37 owns their contract and clock.inc is where a
; reader looks for them. They are assembled HERE because this page is their
; only caller, so they belong in this page's image rather than in the kernel:
; the panel is shut almost always, and an editor for a shut window was 329
; bytes of .text that every machine carried all session.
;
; Not in clock.inc, and that is a layout fact rather than a preference:
; `.modc` is ONE image whose offset 0 must be modc_hdr, NASM lays a section
; out in source order, and kernel.asm %includes clock.inc BEFORE ctrl.inc - so
; a `section .modc` block over there would land in front of the header and the
; loader would check a header that is not one.
;
; DS is KERNEL_SEG here exactly as it was in .text, so every [clk_*] below is
; unchanged. What DID change is the six formatters these reach: those stay
; resident (clk_fmt draws the bar from five of them, clk_inc_sec's day carry
; reaches the sixth), so each is far-called through its cw_clk_* thunk in
; kernel.asm. os88ovlchk.py refuses any of them written near.
; =============================================================================

; -----------------------------------------------------------------------------
; clk_fld_str - format ONE field for the Date/Time page (SPEC.md 31.5)
; in:  AL = field: 0 month, 1 day, 2 year, 3 hour, 4 minute, 5 second,
;      6 meridiem (12-hour mode only)
; out: SI = clk_fbuf, the field alone, always its full width (zero-padded -
;      a field is a fixed-width editable cell whose highlight box must not
;      change size under it, so unlike clk_fmt the 12-hour hour keeps its
;      leading zero: '12', '01'..'11')
; clobbers: nothing else
; Reads the LAST SNAPSHOT and does not take one: a caller drawing several
; fields (cp_time_rows) calls clk_snapshot once, so its whole row is one
; instant.
; -----------------------------------------------------------------------------
clk_fld_str:
    push ax
    push bx
    mov bx, clk_fbuf
    mov ah, 4                   ; the snapshot's byte fields sit sec, min,
    cmp al, 2                   ; hour, day, mon - so field f is the byte
    jb .byte                    ; (4 - f) past clk_sn_sec for the month and
    je .year                    ; the day, and (5 - f) for the time
    cmp al, 6
    je .mer
    inc ah
.byte:
    sub ah, al
    mov al, ah
    cbw
    xchg si, ax                 ; SI = that offset (and SI is the output
    mov al, [si+clk_sn_sec]     ; anyway, reloaded at .done)
    cmp si, 4
    je .mon
    cmp si, 2
    jne .two                    ; the day, the minute, the second
    cmp byte [clk_h12], 0       ; the hour
    je .two
    CPXK clk_h12h ; AL = 1..12, still zero-padded below
.two:
    CPXK clk_put2
    jmp short .done
.mon:
    CPXK clk_put_mon
    jmp short .done
.mer:
    mov al, [clk_sn_hour]       ; 6: the meridiem
    CPXK clk_ampm ; AL = 'A' or 'P'
    mov ah, 'M'                 ; (AX is banked)
    mov [bx], ax
    inc bx
    inc bx
    jmp short .done
.year:
    mov ax, [clk_sn_year]
    push cx                     ; clk_put4 spends CL on its divisor and this
    CPXK clk_put4               ; routine "clobbers nothing else" - the bank
    pop cx                      ; is here, in the image, and not resident
.done:
    mov byte [bx], 0
    mov si, clk_fbuf
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; clk_fld_adj - step one field, with wrap (SPEC.md 31.5)
; in:  AL = field (as clk_fld_str), BL = +1 or -1
; out: nothing (all registers preserved)
;
; A month or year step re-clamps the day to the new month's length, so
; 31 March minus one month is 28 February and never 31 February. The hour
; is always stored and stepped 0..23 - 12-hour mode is a rendering of it,
; not a second representation - so field 6 (the meridiem) is the only thing
; that moves by 12, and either sign of the step flips it. Any edit restarts
; the sub-second accumulator from now (setting the seconds to a value and
; having it advance a tenth of a second later would be wrong), posts
; [clk_dirty], which the panel's close spends on the RTC (SPEC.md 37.94),
; and posts [clk_barq] so the menu bar follows even when it is not showing
; seconds.
; -----------------------------------------------------------------------------
clk_fld_adj:
    push ax
    push bx
    push cx
    push dx
    pushf                       ; one edit = one critical section, so a
    cli                         ; reader never catches the day mid-clamp
    mov ah, bl                  ; AH = the step, +1 or -1
    mov bl, 4                   ; --- the five plain byte fields: the live
    cmp al, 2                   ; clock is sec, min, hour, day, mon, so field
    jb .byte                    ; f is the byte (4 - f) past clk_sec for the
    je .year                    ; month and the day and (5 - f) for the time
    cmp al, 6                   ; - clk_fld_str's arithmetic - and its range
    je .mer                     ; is clk_frng's row: CL the min, CH the max,
    inc bx                      ; a max of 0 meaning the month's own length
.byte:
    sub bl, al
    xor bh, bh
    shl bx, 1
    mov cx, [cs:bx+clk_frng]
    shr bx, 1
    or ch, ch
    jnz .have
    mov al, [clk_mon]           ; the day: max = this month's length
    CPXK clk_mlen
    mov ch, al
.have:
    mov al, [bx+clk_sec]
    call clk_step
    mov [bx+clk_sec], al
    jmp short .fixday           ; a month may have got shorter under the day;
                                ; after any other field it is already inside
.mer:
    mov al, [clk_hour]          ; 6: the meridiem - +-12 hours, either sign:
    add al, 12                  ; AM -> PM, and PM wraps round to AM
    cmp al, 24
    jb .merset
    sub al, 24
.merset:
    mov [clk_hour], al
    jmp short .done
.year:
    mov bx, [clk_year]
    mov al, ah
    cbw
    add bx, ax                  ; the step, either sign
    cmp bx, CLK_YMIN
    jae .ylo
    mov bx, CLK_YMAX            ; below the first year: wrap to the last
.ylo:
    cmp bx, CLK_YMAX
    jbe .yset
    mov bx, CLK_YMIN            ; past the last: wrap to the first
.yset:
    mov [clk_year], bx

.fixday:                        ; the month (or the leap year) may have got
    mov al, [clk_mon]           ; shorter under the current day
    CPXK clk_mlen
    cmp [clk_day], al
    jbe .done
    mov [clk_day], al

.done:
    mov ax, [ticks]             ; the new second starts now
    mov [clk_last], ax
    mov word [clk_acc], 0
    mov byte [clk_dirty], 1     ; the panel's close writes the RTC (SPEC.md 37.94)
    mov byte [clk_barq], 1      ; ...and ui_task step 4 refreshes the bar,
                                ; which may otherwise be a minute from
                                ; noticing
    popf
    jmp kretm_dx

; -----------------------------------------------------------------------------
; clk_step - add a signed step to a byte, wrapping into a closed range
; in:  AL = value, AH = step (+1 / -1), CL = range min, CH = range max
; out: AL = the wrapped value
; clobbers: nothing else (flags)
; Values are small unsigned bytes, so stepping down from 0 lands on 0xFF -
; above the max - and the step's sign is what tells the two overflows apart.
; -----------------------------------------------------------------------------
; clk_fld_adj's plain fields' ranges, {min, max} by offset past clk_sec
; (sec, min, hour, day, mon); a max of 0 = the month's length.
clk_frng:
    db 0, 59                    ; second
    db 0, 59                    ; minute
    db 0, 23                    ; hour
    db 1, 0                     ; day
    db 1, 12                    ; month

clk_step:
    add al, ah
    cmp al, ch
    jbe .lo
    test ah, ah
    jl .under                   ; 0xFF from a -1: wrap to the top
    mov al, cl                  ; past the max: wrap to the bottom
    ret
.lo:
    cmp al, cl
    jae .out
.under:                         ; (the two wraps to the top are one: driver
    mov al, ch                  ; size pass 2) below the min, or 0xFF
.out:
    ret

section .modc                   ; the on-demand image (SPEC.md 2.8): a segment
                                ; of its own with DS still KERNEL_SEG, so
                                ; every reference below - this module's own
                                ; strings included - is unchanged


; -----------------------------------------------------------------------------
; cp_flush_x - persist every Control Panel setting (SPEC.md 31.8/51.5)
; in:  nothing
; out: nothing (all registers preserved)
;
; **NOT called by a page, and no longer callable by one.** cp_flush_close_x
; calls it, from the two ways the panel stops existing, and nothing else does -
; a page that changed something sets [cp_wdirty] and returns (SPEC.md 31.8, and
; the flag's own comment for why that is a rule rather than a default). It is
; a near call inside the module's core (.modc) with no .text thunk in front of
; it, so a page, a driver's page or an API cell cannot reach it even by naming
; it.
;
; It is one write of one small file (CFG_FBUF bytes, every key in
; driver.inc's CFG_DATA), and the file carries the whole panel - the driver
; list, the sound route, the clock options, the scheduler mode, the theme and
; the rest - so there is no per-setting bookkeeping to keep in step.
;
; It writes ONCE, when the panel closes, rather than on every click. A floppy
; write is ~a second on the floor machine and the panel is frozen for it, so
; a session of trying settings out used to cost a second per click. Pages mark
; [cp_wdirty] instead and cp_flush_close_x spends it.
;
; What that gives up is the crash window: a machine switched off with the
; panel still open loses whatever was changed. That is the deliberate trade -
; the settings are a convenience, not a document - and it is bounded by
; flushing on the two ways the panel can go away, teardown and reboot, rather
; than on the one obvious one.
;
; **A FAILED WRITE IS SAID AS A TOAST** (SPEC.md 59.6). It used to be carried
; in [cp_dsave] to the Drivers page's caption - the only page with room for it
; - and reported the NEXT time the panel was opened, because by the time the
; write happens the page is gone. That is a verdict stored to be found later,
; which is exactly what a toast replaces: it says so WHEN IT HAPPENS, on the
; bar, which no window can cover and which is still there after this one is
; destroyed. [cp_dsave] survives for its other job - cp_flush_close_x leaves
; [cp_wdirty] set on failure, so the next close retries rather than silently
; dropping the settings.
;
; It is said AFTER the write and not before. That used to be forced - the
; write arms SPEC.md 12.8's file-activity widget, which shared the strip's
; pixels and retired it - and since SPEC.md 59.8 moved the strip into the
; clock's field the two are independent and the ordering is merely the honest
; one: the message IS the verdict, and drv_cfg_save is what produces it.
; -----------------------------------------------------------------------------
cp_flush_x:
    push ax
    push bx
    push cx
    call cp_cfg_save            ; SPEC.md 51.5.3: the writer is in THIS image
    mov bl, 0                   ; BL = the verdict, stored once below
    jnc .have
    mov bl, 2                   ; the write itself failed: full, protected, I/O
    cmp ax, FERR_NODISK         ; ...as against no disk in A: at all, or a disk
    je .wrongdisk               ; that is not the SYSTEM one (SPEC.md 51.5.1),
    cmp ax, FERR_NOENT          ; which is one thing the user can act on and so
    jne .have                   ; earns a message that says what to do
.wrongdisk:
    mov bl, 1
.have:
    mov [cp_dsave], bl
    push si
    push es
    CP_ESIMG                    ; every line is this image's, out through
                                ; ES = CS - set once for both arms (driver
                                ; size pass 2). The save's verdicts were a
                                ; resident word table and three resident
                                ; lines for a message only this image ever
                                ; says (kernel size pass 9)
%ifdef OS88_DRIVERS
    cmp byte [cs:cp_fdno], 0    ; the save turned Cylinder back to Auto
    je .verdict                 ; (SPEC.md 31.14): ONE line on the bar, so
    CSDO mov byte [CSEG cp_fdno], 0 ; it is chosen before the toast and not
    or bl, bl                   ; drawn over 'Settings Saved' after it -
    jne .fdback                 ; BL is [cp_dsave]
    mov si, [cs:cp_fdnop]       ; a POINTER to image data, read `cs:` - the
                                ; core has no cp_stage (that is .modu's), and
                                ; the line goes out through ES = CS
    jmp short .tell
.fdback:
    mov byte [drv_cfg+CFG_FDR], 2   ; ...but a FAILED save's line is the news,
                                ; and the pick goes back to Cylinder so the
                                ; retry [cp_wdirty] promises tests it again -
                                ; [cp_fdbsd] is still owed - rather than
                                ; saving Auto and saying 'Settings Saved'
.verdict:
%endif
    cmp bl, 1                   ; [cp_dsave] = 1, no system disk: its drive
    jne .tab                    ; letter copied in from the resident
    mov al, [cp_s_nodrv]        ; [cp_s_nodrv], which the mount stamps
    CSDO mov [CSEG cp_s_dsdrv], al ; (disk.inc, SPEC.md 52.10.3; the line was
    mov bl, 4                   ; resident for it until kernel size pass 16)
.tab:
    mov bh, 0                   ; 0, 2 or 4: the verdict IS the table's offset -
    mov si, [cs:bx+cp_dsvt]     ; a POINTER to image data, read `cs:` (SPEC.md
                                ; 2.8.6, cp_fdnop's shape)
.tell:
    xor cx, cx                  ; a toast COPIES its line, so image data is
    KDOOR toast_show                ; fine for the drop that follows
    pop es
    pop si
    jmp kretm_cx
cp_dsvt:    dw cp_s_dsok, cp_s_dserr, cp_s_dsdsk ; [cp_dsave] = 0, 2 and 1, read `cs:`
TOASTSTR cp_s_dsok, 'Settings Saved'
TOASTSTR cp_s_dserr, 'Not saved: disk error'
TOASTRUN cp_s_dsdsk
            db 'Not Saved: No Sys in '
cp_s_dsdrv: db 'A:', 0          ; the letter, copied in above: the system
                                ; volume is not A: on a machine booted from a
                                ; hard disk, and a message that names the
                                ; wrong drive is worse than one that names none
TOASTEND

; -----------------------------------------------------------------------------
; cp_flush_cfg - [cp_wdirty]'s half of cp_flush_close_x, and the SETTINGS
;                CORE's door (SPEC.md 2.8.7)
; in:  nothing
; out: nothing (all registers preserved)
;
; A desktop gesture that wrote a placement ends here with nothing but the core
; loaded, so this may not reach the clock's half below it, which is the
; panel's and lives in .modu.
; -----------------------------------------------------------------------------
cp_flush_cfg:
    cmp byte [cp_wdirty], 0
    je .out
    call cp_flush_x
    cmp byte [cp_dsave], 0      ; the write failed: KEEP the flag, so closing
    jne .out                    ; the panel again - or rebooting - tries once
    mov byte [cp_wdirty], 0     ; more rather than dropping the settings
.out:
    ret

%ifdef KERN_BIG
; -----------------------------------------------------------------------------
; cp_toast / sc_m_say - put one line on the bar (SPEC.md 59), the image's way
; in:  SI -> a NUL string: in KERNEL_SEG (cp_toast - a staged cp_sbuf line or a
;      resident one) or in THIS IMAGE (sc_m_say - a toast COPIES its line, so
;      image data is fine for a drop that follows)
; out: nothing (every register preserved, as toast_show itself does)
;
; IN THE CORE (.modc), because the desktop gestures' refusals say themselves
; through it with nothing but the core loaded (SPEC.md 2.8.7). It is the
; push/stage/pop that six sites spelt out around the one far call (CTRL.DRV
; size pass 1); kern_small has no caller but cp_flush_x, which keeps its own.
; -----------------------------------------------------------------------------
sc_m_say:
    push es
%ifdef KERN_MEGA
    call cp_esimg               ; the IMAGE's data segment (kern_mega)
    jmp short cp_toast2
%else
    PUSH_CSDATA
    jmp short cp_toast1
%endif
cp_toast:
    push es
    push ds
cp_toast1:
    pop es
cp_toast2:
    push cx
    xor cx, cx                  ; CX = 0: TOAST_TICKS
    KDOOR toast_show
    pop cx
    pop es
    ret
%endif
%ifdef KERN_MEGA
; cp_esimg - CP_ESIMG's body (kernel.asm): ES = this image's data segment,
; through mega_csdata as PUSH_CSDATA does it. Every register and FLAGS kept
cp_esimg:
    PUSH_CSDATA
    pop es
    ret
%endif

section .modu                   ; ...the clock's half is the PANEL's: only a
                                ; Date & Time edit sets [clk_dirty], and the
                                ; core never runs while a panel is open
; -----------------------------------------------------------------------------
; cp_flush_close_x - spend [clk_dirty] and [cp_wdirty], if there is anything
;                    to spend
; in:  nothing
; out: nothing (all registers preserved)
;
; Called from the Control Panel's teardown (app_close_win, SPEC.md 29.4) and
; from the reboot path (SPEC.md 12.3) - the two ways the panel stops existing.
; Minimizing is NOT one of them: the panel is still open, and hiding it is not
; a decision to save.
;
; Safe to call when nothing changed, when the panel was never opened, and when
; no disk is in the drive: the flag gates the first two and drv_cfg_save's own
; failure path handles the third.
; -----------------------------------------------------------------------------
cp_flush_close_x:
    push ax
    push dx
    mov al, 3                   ; private RELEASE of the sample's glyph hold
    mov dh, 0xFF
    call COLD_SEG:kl_control_x
    pop dx
    pop ax
%ifdef OS88_DRIVERS
    call cp_bk_drop             ; a restore still waiting for the system disk
%endif                          ; gives its claim back (SPEC.md 31.17)
%ifdef OS88_RTC
    cmp byte [clk_dirty], 0     ; THE HARDWARE CLOCK FIRST (SPEC.md 37.94), and
    je .cfg                     ; before the floppy: this is port I/O in
    mov byte [clk_dirty], 0     ; microseconds where drv_cfg_save below is two
    call clk_rtc_write          ; seconds of motor, and a write that fails
.cfg:                           ; leaves nothing to retry either way
%else
    mov byte [clk_dirty], 0     ; SPEC.md 37.0.1: no chip to write the setting
                                ; to, so the edit is the SESSION's and the
                                ; flag is cleared rather than acted on
%endif
    jmp cp_flush_cfg            ; ...and the settings, in the core

; =============================================================================
; The Sound page (SPEC.md 31.7/34.8)
;
; WHICH SOUND HARDWARE THE MACHINE USES. Three radio rows on the Display
; page's geometry, and a Test button under them that plays a tone through
; whatever is selected - so the answer to "did that do anything?" is one click
; away and does not need an app.
;
; The rows are a LADDER, not three devices: PC Speaker is the resident sink
; every machine has, AdLib adds the FM tier, and Sound Blaster adds the stream
; tier on top of it. Every Sound Blaster carries an OPL2, so an SB owner who
; picks AdLib is not giving up their card - they are giving up the DMA buffer,
; the IRQ and the worker task that only the stream tier needs. On a 128KB
; machine that is 12KB of a 55KB heap back, which is the whole reason the
; middle rung exists.
;
; A ROW IS GREYED FOR MISSING HARDWARE AND NEVER FOR MISSING MEMORY, and the
; line between those two is the whole design of this page:
;
;   - **Hardware is a fact the driver already established.** DSV_TIERS is a
;     bitmap of the tiers it COULD provide, decided at attach from what its
;     probes found and never touched by a tier change (SPEC.md 51.2). So the
;     page reads one word and greys what the machine does not have. It does
;     not ask the driver to look again, because an ISA card cannot arrive
;     while the machine is running and looking again is EXPENSIVE: the Sound
;     Blaster scan is six base addresses with a DSP reset timeout each and
;     then a slow retry on 220h, about a sixth of a second on a machine with
;     no card - spent on the UI task under the gfx lock, so the user sees the
;     desktop freeze on a click that then does nothing.
;   - **Memory is not a fact anyone has.** Whether the heap can fund a
;     page-safe 12KB right now is answerable ONLY by making the claim:
;     mem_avail reports the largest free run and says nothing about whether a
;     64KB-page-safe base exists inside it, so only mem_claim_dma's own scan
;     knows (SPEC.md 50.3). The click therefore tries, and cp_snd_note reports
;     what came back. Greying on a guess would keep a machine that has the
;     room off a tier it can afford.
;
; That second half is the one place this page departs from the sw_avail idiom
; (SPEC.md 31.3), and deliberately: sw_canfit is a real predicate and
; mem_claim_dma has none.
;
; A driver that publishes DSV_TIERS = 0 said nothing, and is taken at its
; word: every row stays live and the click finds out the slow way, which is
; exactly the behaviour before the cell existed.
; =============================================================================

CPS_B3Y2  equ CP_PR0Y + 3*CP_PROWH + CP_GW + 3  ; 101: row 3's (the Covox)
CPS_NROW  equ 4                         ; the tier rows (SPEC.md 34.14 made it
                                        ; four, and moved what is below them
                                        ; down a row pitch: the content is 132
                                        ; high and the notice ends at 131)
CPS_LY    equ CP_PR0Y + 3*CP_PROWH      ; 86: the Covox row's glyph top...
CPS_LX0   equ 66                        ; ...and its three PORT radios, LPT1
CPS_LDX   equ 50                        ; to LPT3 beside the label, 50 apart:
CPS_LLX   equ 16                        ; each glyph, then its 'LPTn' 16 on.
                                        ; The last ends at 66+100+16+32 = 214,
                                        ; inside the pane's 222
CPS_BTX1  equ CP_PGX                    ; the Test button
CPS_BTX2  equ CP_PGX + 44
CPS_BTY1  equ 104
CPS_BTY2  equ 119
CPS_NOTEY equ 124                       ; the refusal notice's text row
%if CPS_NOTEY + 8 > CP_CH
%error "the Sound page's notice line runs off the pane"
%endif
%if CP_B0Y2 - CP_B0Y1 + 1 != CP_PROWH || CPS_B3Y2 != CP_B0Y1 + CPS_NROW*CP_PROWH - 1 || CPS_B3Y2 >= CPS_BTY1
%error "cp_snd_click finds the tier row by dividing by the pitch: the bands must tile it from CP_B0Y1, and end above the Test button"
%endif
%if CPS_LY != CP_PR0Y + (CPS_NROW - 1) * CP_PROWH || CPS_NROW != 4
%error "the Sound page steps from its last tier row to the Covox's ports, and cp_snd_tbit's port entries follow four rows"
%endif                                  ; (and a port's entry CPS_NROW + n IS
                                        ; its tier SND_RT_LPT + n: snd.inc
                                        ; holds SND_RT_LPT at 4 to say so)
section .text


; The last click's refusal, as a DRVE_* (0 = the last click was fine, and the
; notice line is blank). .text with an initialiser, like everything else
; here: the value is the boot answer, written down as a decision.
cp_snd_err: db 0
section .modu                   ; the on-demand image (SPEC.md 2.8): a segment
                                ; of its own with DS still KERNEL_SEG, so
                                ; every reference below - this module's own
                                ; strings included - is unchanged

; Which row a click asked for, in [snd_route] order, so the band test is an
; index rather than a ladder of compares - and the same rows as DSV_TIERS
; bits, which is a table rather than a shift because cp_snd_rowok promises to
; clobber nothing and a variable shift count costs CL. In the image, read
; [cs:] (kernel size pass 8).
cp_snd_tiers: db SND_RT_SPK, SND_RT_FM, SND_RT_SB
                                ; (no fourth: the Covox row's click is a
                                ; question of PORT, and .lpt answers it)
cp_snd_tbit:  db 0, 1 << SND_RT_FM, 1 << SND_RT_SB, 7 << SND_RT_LPT
              db 1 << SND_RT_LPT, 2 << SND_RT_LPT, 4 << SND_RT_LPT
                                ; (the Covox row is live when ANY of LPT1..3
                                ; answered; its three port radios follow it
                                ; as entries CPS_NROW + n)
cp_snd_lbl:   dw cp_s_sspk, cp_s_sfm, cp_s_ssb, cp_s_slpt
                                ; the rows' labels, in the same order


; -----------------------------------------------------------------------------
; cp_snd_paint - the page: heading, four tier rows, the Test button, notice
; in:  DI = pane left, BP = pane top; gfx lock held
; out: nothing (all registers preserved)
; -----------------------------------------------------------------------------
cp_snd_paint:


    xor bx, bx                      ; BX = row 0..3
    lea cx, [di+CP_PLX]             ; the labels' x, and row 0's baseline:
    lea dx, [bp+CP_PR0Y+CP_PLDY]    ; cp_run keeps both, so the loop steps DX
.lbl:
    mov al, bl
    call cp_snd_rowok               ; greyed rows still draw - they are what
    call cp_pencf               ; the machine does not have, and a missing
                                    ; row would just look like a shorter list
    CPSTAGEN cp_snd_lbl             ; the four fixed labels, in ladder order:
                                    ; AL = BL still (cp_snd_rowok and the pen
                                    ; keep it)
    call cp_run
    add dx, CP_PROWH
    inc bx
    cmp bl, CPS_NROW
    jb .lbl
    sub dx, CP_PROWH                ; THE COVOX'S PORTS: 'LPT1'..'LPT3' on the
    add cx, CPS_LX0 + CPS_LLX - CP_PLX  ; last row's baseline, each greyed
.lpt:                               ; when that port did not answer. BX runs
    mov al, bl                      ; on from the rows: CPS_NROW + n is the
    call cp_snd_rowok               ; port's entry everywhere on this page
    call cp_pencf
    CPSTAGE cp_s_slptn
    add [si+3], bl                  ; the digit, staged: '1' + n
    call cp_run
    add cx, CPS_LDX
    inc bx
    cmp bl, CPS_NROW + 3
    jb .lpt
    call cp_penlive

%ifdef KERN_BIG
    call cp_snd_ctls            ; the tiers and the Test button
%else
    call cp_snd_test
    call cp_snd_radios
%endif
    jmp cp_snd_note


; -----------------------------------------------------------------------------
; cp_snd_rowok - is tier row AL selectable? (module internal)
; in:  AL = 0 speaker, 1 AdLib, 2 Sound Blaster, 3 Covox - or CPS_NROW + n,
;      the Covox's port LPTn+1, which is live only on its own DSV_TIERS bit
;      SND_RT_LPT + n (SPEC.md 34.14): the "driver said nothing" shortcut is
;      for a ROW. It was cp_snd_lptok, a second body, until kernel size pass 10
; out: CF = 0 yes; CF = 1 no - the hardware that row names is not here
; clobbers: nothing (flags)
;
; ONE test for every driver row, because all ask the same question and the
; driver answered it once, at attach. The bits are in the low byte for every
; SND_RT_* there is (they are 1..4), so this is a byte test. The Covox's bit
; says a parallel PORT answered, which is all a probe can say (SPEC.md 34.14).
; -----------------------------------------------------------------------------
cp_snd_rowok:
%ifndef OS88_DRIVERS            ; kern_small: NOTHING IS EVER PUBLISHED, so the
    cmp al, 1                   ; speaker's row is the only live one - CF = 1
    cmc                         ; for every other (kernel size pass 11; the
    ret                         ; arm below reads drv_owner's zeros to say so)
%else
    or al, al
    jz .yes                     ; the PC speaker is resident and needs no
                                ; driver at all: never refused
    cmp word [drv_owner], 0
    je .no                      ; nothing published: the speaker is all the
                                ; machine has
    cmp al, CPS_NROW
    jae .bit                    ; a Covox PORT is live on its own bit alone
    cmp word [drv_svc+DSV_TIERS], 0
    je .yes                     ; a driver that did not answer is taken at its
                                ; word - the click finds out the slow way,
                                ; which is what every row used to do
.bit:
    push bx
    mov bl, al
    xor bh, bh
    mov bl, [cs:bx+cp_snd_tbit]
    test byte [drv_svc+DSV_TIERS], bl
    pop bx                      ; POP does not touch flags
    jz .no
.yes:                           ; CF = 0 on every way in: `or`, `test` and a
    ret                         ; compare with 0 (driver size pass 2, -1)
.no:
    stc
    ret
%endif

; -----------------------------------------------------------------------------
; cp_snd_row - which row is EFFECTIVELY live? (module internal)
; in:  nothing
; out: AL = 0 speaker, 1 AdLib, 2 Sound Blaster, 3 Covox
; clobbers: AL (the output), flags
;
; The dot follows the effective tier, not the stored setting, so it can never
; claim hardware that is not sounding. The two disagree in exactly one case: a
; disk written on a machine with a Sound Blaster, carried to one without.
; [snd_route] keeps SND_RT_SB there - taking the setting away would mean the
; disk stopped working when it went home - and the dot honestly shows AdLib or
; the speaker, whichever the driver actually reached.
; -----------------------------------------------------------------------------
cp_snd_row:
%ifndef OS88_DRIVERS            ; kern_small: the speaker, whatever SYSTEM.CFG
    xor al, al                  ; says - the arm below reads drv_svc's zeros
    ret                         ; to the same answer (kernel size pass 11)
%else
    mov al, [snd_route]
    cmp al, SND_RT_SPK
    je .spk
    cmp al, SND_RT_LPT
    jb .nlpt                    ; SND_RT_LPT + n, a Covox on LPTn+1
    test byte [drv_svc+DSV_CAPS+1], SND_CAP_LPTDAC >> 8
    jz .fm                      ; a Covox setting whose port has gone is the
    mov al, 3                   ; AdLib tier (snd_tier), and the dot says so
    ret
.nlpt:
    cmp al, SND_RT_FM
    je .fm                      ; AUTO and SB both take the best tier up
    cmp word [drv_svc+DSV_STREAM], 0
    jne .sb
.fm:
    cmp word [drv_svc+DSV_TONE], 0
    jne .adlib
.spk:
    xor al, al
    ret
.adlib:
    mov al, 1
    ret
.sb:
    mov al, 2
    ret
%endif

; -----------------------------------------------------------------------------
; cp_snd_radios - the four glyphs (module internal)
; in:  DI = pane left, BP = pane top; gfx lock held
; out: nothing (all registers preserved; leaves [gfx_color] = CBLACK)
;
; THE GLYPH IS GREYED TOO, not just the label beside it, which is SPEC.md 47
; rule 2 - grey the WHOLE control - and not a workaround for anything.
;
; Both halves take cp_snd_rowok's pen through gfx_pen_cf, and on mono the two
; reductions differ in kind but agree in meaning: the ring is drawn with
; gfx_pixel, so gfx_ink maps CDGRAY to the 50% dither and it comes out DOTTED;
; the label is a font cell, so font_ink masks a flagged glyph and it comes out
; a CHECKERBOARD. Dark grey on VGA, dithered on the other two, and on all
; three the whole row reads as disabled.
;
; This comment used to say the label could not carry it - that a dithered 8x8
; glyph was unreadable and mono had no grey to draw a letter in, so the ring
; had to say it instead. That was false, and false about the renderer sitting
; underneath it: [gfx_dis] has masked disabled text since SPEC.md 47 landed.
; Go and look at the Display page's 'Double Buffered' on CGA.
; -----------------------------------------------------------------------------
; -----------------------------------------------------------------------------
; cp_snd_test - the Sound page's Test button (module internal)
; in:  DI = pane left, BP = pane top; gfx lock held
; out: nothing (all registers preserved)
;
; Lifted out of cp_snd_paint whole so that cp_ctlpaint can redraw it alone
; when it goes down or comes up (SPEC.md 13.8.3) - the page's other controls
; already had painters of their own and this one did not.
;
; IT TAKES THE FILL NOW, which the inline version deliberately did not: it
; was drawn once onto a pane cp_page had whited and nothing redrew it in
; place. A pressed state IS a redraw in place, and the ground under it is the
; other state of itself (apps/os88ui.inc's OS88UI_FILL note).
; -----------------------------------------------------------------------------
cp_snd_test:                    ; the Test button, through the shared
%ifdef KERN_BIG                 ; control (apps/os88ui.inc) like every
    CPBTN CPS_BTX1, CPS_BTY1, CPS_BTX2, CPS_BTY2, cp_s_stest, 1 ; other button
%else                           ; in the machine
    call kentm_bp
    CPKRECT CPS_BTX1, CPS_BTY1, CPS_BTX2, CPS_BTY2 ; BX = os88ui_krect
    CPSTAGE cp_s_stest          ; ...falling into cp_btfill
%endif
; cp_btfill / cp_btdn - THE SHARED TAIL of the panel's buttons: Set Primary,
; Test, Screen Saver, the clock's + and -, and Ports / Back. Entered by a JUMP
; from a routine that opened with kentm_bp, whose bank the tail spends.
; in: BX = os88ui_krect (cp_krect), SI = the staged label, AL = the control
;     id (kern_big: pressed if it is the one down, SPEC.md 13.8.3); at
;     cp_btdn, DI = os88ui_btn's flag word already (cp_vid_btn's greying).
; Five routines spelt it out each (kernel size pass 12).
cp_btfill:
    mov di, OS88UI_FILL             ; DI is the pane's left edge everywhere in
                                    ; this file and the flags word wants it -
                                    ; the one place that has to bank it is the
                                    ; kentm_bp every button opens with
cp_btdn:
%ifdef KERN_BIG
    call cp_dnbtn
%endif
    call cp_bemit
    jmp kretm_bp

; -----------------------------------------------------------------------------
cp_snd_radios:
    call kentm_si                ; KENT: push ax..si
    call cp_snd_row             ; BH = the row that owns the dot
    mov bh, al
    xor bl, bl                  ; BL = the glyph: 0..3 the tier rows, then
    lea cx, [di+CP_PGX]         ; CPS_NROW + n the Covox's port LPTn+1
    lea dx, [bp+CP_PR0Y]        ; (SPEC.md 34.14), beside the last row - ONE
.r:                             ; loop for all seven since kernel size pass 10
    mov al, bl
    call cp_snd_rowok           ; ...and the same predicate cp_snd_paint gave
    mov ax, OS88UI_GRADIO       ; the label, so the two halves of a row can
    adc ah, 0                   ; never disagree about being disabled - the
                                ; answer travels as the FLAG now instead of as
                                ; a pen the caller sets first, so AH = 1 when
                                ; the row would refuse (ADC after a `mov` that
                                ; does not touch CF)
    cmp bl, bh
    je .on
    cmp bh, CPS_NROW - 1        ; THE COVOX ROW owns the dot - its tier is up
    jne .draw                   ; and the driver has the DAC (cp_snd_row) - so
    cmp bl, [snd_route]         ; the port it names has one as well: port n is
    jne .draw                   ; glyph CPS_NROW + n and tier SND_RT_LPT + n,
.on:                            ; one number. It never claims a port that is
    mov al, OS88UI_GRADIO | OS88UI_GON  ; not sounding, which is the rows' rule
.draw:
%ifdef KERN_BIG
    push bx                     ; ids 2..8, the Test button being 1
    mov bh, bl
    add bh, 2
    call cp_dngly
    pop bx
%endif
    call cp_gemit                ; ...which leaves the pen LIVE by itself, so
    inc bx                      ; the gfx_pen_live that used to close this
    cmp bl, CPS_NROW            ; loop is gone too
    jb .down                    ; a row: the next one down
    jne .step                   ; the first port: across from the last row,
    add cx, CPS_LX0 - CP_PGX - CPS_LDX  ; on its glyph top...
.step:
    add cx, CPS_LDX             ; ...and each port after it, along
    cmp bl, CPS_NROW + 3
    jb .r
    jmp kretm_si
.down:
    add dx, CP_PROWH
    jmp short .r

; -----------------------------------------------------------------------------
; cp_snd_note - the notice line: why the last click did not take (internal)
; in:  DI = pane left, BP = pane top; gfx lock held
; out: nothing; DI and BP kept, AX..SI NOT (driver size pass 2): every caller
;      is a page proc, whose bank is cp_item_paint's or cp_item_click's, or
;      cp_tick_x, which banks for itself, and none reads them after
;
; Blank unless a tier change was refused, and it uses the LOADER's strings
; (drv_errstr) because a tier that cannot be had and a driver that cannot be
; loaded fail for the same two reasons - no hardware, or no memory - and one
; vocabulary for both is one less thing for the user to map.
; -----------------------------------------------------------------------------
cp_snd_note:
    xor si, si                  ; SI = the note, or 0 for none: cp_drv_line
    mov bl, [cp_snd_err]        ; takes both, and the line is usually empty
    or bl, bl
    jz .draw
    cmp bl, DRVE_NERR           ; the code came out of a driver, and a table
    jae .draw                   ; index is not a thing to take on trust
    xchg ax, bx
    call drv_errstg             ; SI -> the loader's words, staged
.draw:
    lea dx, [bp+CPS_NOTEY]
    mov ax, CP_PMX              ; nothing to this line's left on this page
    jmp cp_drv_line             ; the strings differ in length, so the TAIL is
                                ; what gets cleared - after the run, not before

; -----------------------------------------------------------------------------
; cp_snd_click - a click inside the Sound page
; in:  DI = pane left, BP = pane top, CX = pane-relative x, DX = pane-relative
;      y; gfx lock held by the caller
; out: nothing (all registers preserved)
;
; A tier change is ASKED FOR, not asserted: drv_tier carries the candidate to
; the driver, which may have to claim memory for it, and only an answer of yes
; stores it. That order is what lets the AdLib -> Sound Blaster switch simply
; try - there is no predicate to pre-check with, and refusing on a guess would
; keep a machine that has the room off a tier it can afford (SPEC.md 34.8).
; -----------------------------------------------------------------------------
cp_snd_click:
    cmp dx, CPS_BTY1            ; --- the Test button ------------------------
    jl .rows
    cmp dx, CPS_BTY2
    jg .tout                    ; (.tout: .done is past a short jump's reach
    cmp cx, CPS_BTX1            ; from here, and a relaxed jcc is five bytes)
    jl .tout
    cmp cx, CPS_BTX2
    jg .tout
%ifdef KERN_BIG
    mov al, 1                   ; the Test button
    call cp_ctl
    jc .tout
%endif
    mov ax, 660                 ; one second of a tone through whatever the
    mov cx, 18                  ; page currently selects. UI priority, so it
    mov dl, SND_PRI_UI          ; outranks anything a package is playing -
    call KERNEL_SEG:apic_osapi_snd_tone       ; the user asked for it
.tout:                          ; NO BANK: cp_item_click's is the page's
    ret                         ; (driver size pass 2)

.rows:
    mov ax, dx                  ; --- the four tier rows --------------------
    sub ax, CP_B0Y1             ; (the SUB's flags are CMP's: above the first
    jl .done                    ; row's band is not a press)
    mov dl, CP_PROWH            ; BL = the row the y lands in: each band ends
    div dl                      ; one row pitch below the last, so this is the
    cmp al, CPS_NROW            ; ladder of four compares it was, as one
    jae .done                   ; divide (kernel size pass 10). DX is spent:
    mov bl, al                  ; .lpt reads x alone
    call cp_snd_rowok           ; a row whose hardware is not here is refused
    jc .done                    ; without a notice: it is drawn grey, which
                                ; has already said so.
                                ; **AHEAD of cp_ctl, deliberately**, the way
                                ; cpf_vidok and cp_drv_arrowok are: a control
                                ; that will refuse must not arm, or the press
                                ; draws it held and SPEC.md 13.8's "disabled
                                ; outranks down" is broken by this page
    cmp bl, 3
    je .lpt                     ; the Covox row: which PORT is its own question
%ifdef KERN_BIG
    add al, 2                   ; ids 2..5, the Test button being 1
    call cp_ctl
    jc .done
    mov al, bl
%endif
    xor bh, bh
    mov ah, [cs:bx+cp_snd_tiers] ; the SND_RT_* that row asks for
.ask:
    mov byte [cp_snd_err], 0
    cmp ah, [snd_route]
    je .redraw                  ; already the setting: still redraw, because
                                ; the click clears a stale notice
    call cdl_tier               ; ask the driver to move; AL = why not
    jnc .take
    mov [cp_snd_err], al        ; the tier stands where it was, and the notice
    jmp short .redraw           ; line says which of the two reasons
.take:
    mov [snd_route], ah
    call cp_wdset
.redraw:
    call cp_snd_radios
    jmp cp_snd_note
.done:
    ret
.lpt:                           ; --- the Covox row (SPEC.md 34.14) ---------
    mov ax, cx                  ; on a PORT radio: that port, if it answered.
    sub ax, CPS_LX0 - 2         ; On the label: the port already chosen, or
    jl .lab                     ; the first that answered - a Covox tier is
    mov dl, CPS_LDX             ; SND_RT_LPT + n, LPTn+1, and the byte that
    div dl                      ; holds it is the one SYSTEM.CFG already keeps.
                                ; SIGNED first (the SUB's flags are CMP's):
                                ; CX is pane-relative and the gutter left of
                                ; the pane is -8..-1, which an unsigned test
                                ; passed on to a `div` whose quotient then
                                ; overflowed - INT 0, and no handler for it
    cmp al, 3
    jae .done
    add al, CPS_NROW            ; the port's entry, CPS_NROW + n - which IS
    mov bl, al                  ; its tier, SND_RT_LPT + n
    call cp_snd_rowok
    jc .done
%ifdef KERN_BIG
    add al, 2                   ; ids 6..8
    call cp_ctl
    jc .done
%endif
.got:
    mov ah, bl
    jmp short .ask
.lab:
%ifdef KERN_BIG
    mov al, 5                   ; the row's own id
    call cp_ctl
    jc .done
%endif
    call cp_snd_row             ; already a Covox that SOUNDS - the Covox row
    mov ah, [snd_route]         ; owning the dot: re-asking is harmless. One
    cmp al, 3                   ; whose port did not answer here falls to the
    je .ask                     ; first that did, as a setting from another
    mov bl, CPS_NROW            ; machine
.first:
    mov al, bl
    call cp_snd_rowok
    jnc .got
    inc bl
    cmp bl, CPS_NROW + 3
    jb .first
    ret                         ; (cp_snd_rowok passed, so one answered)

%ifdef OS88_DRIVERS             ; THE DRIVERS PAGE'S BODIES are kern_big's alone:
                                ; kern_small loads no driver and cp_items has no
                                ; row for the page (SPEC.md 51.0), so nothing
                                ; there could reach them. They were compiled on
                                ; both while a module byte was thought to cost
                                ; nothing; it costs the claim (SPEC.md 2.8).
                                ; cp_drv_line stays - the Sound page draws its
                                ; note with it
; =============================================================================
; The Drivers page (SPEC.md 31.6/51)
; =============================================================================

; =============================================================================
; The Drivers page's Ports view (SPEC.md 31.15)
;
; Where the network card and the MPU-401 are, for a machine where the drivers'
; own search finds the wrong thing or nothing: one byte each, SYSTEM.CFG's 'EP'
; and 'SP' records - the Ethernet row's and the sound row's blobs (SPEC.md
; 51.9.2). The page EDITS THE BYTES AND NOTHING ELSE, the Floppy page's rule:
; each driver reads its own at ATTACH, before it touches a port, so a pick is
; used the next time the driver loads and the caption says restart.
;
; ON THE DRIVERS PAGE, AND THAT IS THE POINT. A driver's own page exists only
; while it is attached, and the machine that most needs a pinned port is the
; one where the search FAILED - so its driver is not loaded and has no page,
; and the Drivers page is where it says "No hardware found". A ninth static
; page was built first and refused: nine statics and one driver page is ten
; rows, so the list scrolled on every VGA machine with a card and the
; Ethernet page went below the fold (SPEC.md 31.1.5).
;
; A pin is (port - 200h) / 2: 0 is Auto, FFh is Off, and anything else names
; one port - which is also how the caption is built, so the page carries no
; strings for the ports and shows whatever a SYSTEM.CFG holds, even a value
; this build's list does not offer.
; =============================================================================

; -----------------------------------------------------------------------------
; cp_pty - row BL's box top, absolute: DX = BP + CPP_R0Y + BL*CPP_ROWH, BL
; being 0 or 1. Every other register preserved (flags clobbered)
; -----------------------------------------------------------------------------
cp_pty:
    lea dx, [bp+CPP_R0Y]
    or bl, bl
    jz .o
    add dx, CPP_ROWH
.o:
    ret

; cp_ppin - SI = row BX's byte in drv_cfg, BH = 0: row 0 is the Ethernet
; row's blob and row 1 the sound row's, which is the byte ABOVE it (the
; mixer's levels follow the sound pin, SPEC.md 34.15.2)
cp_ppin:
    mov si, drv_cfg + CFG_EPIN
    add si, bx
    ret
                                ; (driver.inc asserts it, at CFG_EPIN)

; cp_plist - SI = row BL's list of pins, in the image; AH = its length
cp_plist:
    mov si, cp_pnl
    mov ah, CPP_NNL
    or bl, bl
    jz .o
    mov si, cp_pml
    mov ah, CPP_NML
.o:
    ret

; cp_pidx - AL = where row BX's pin is in its list (0, Auto, when it is not
; there: a value no build offers steps from the top), AH = the list's length.
; clobbers: CL, SI
cp_pidx:
    call cp_ppin
    mov cl, [si]                ; CL = the pin
    call cp_plist
    xor al, al
.f:
    cmp [cs:si], cl
    je .o
    inc si
    inc ax                      ; AL counts; it stays under AH, so no carry
    cmp al, ah
    jb .f
    xor al, al                  ; not found
.o:
    ret

; -----------------------------------------------------------------------------
; cp_pval - row BX's VALUE (BH = 0): 'Auto', 'Off ' or the port in its box,
; and the two arrow cells that step it, each greyed at its end of the list.
; The paint and the click both draw the two together, so they are one routine
; (kernel size pass 12). Registers preserved
;
; Always FOUR cells of caption, so one opaque run covers whatever the last
; one was and the box writes each pixel once (PERFORMANCE.md rule 2).
; -----------------------------------------------------------------------------
cp_pval:
    call kentm_si
    call cp_ppin
    mov al, [si]
    mov si, cp_sbuf
    mov word [si], 'Au'
    mov word [si+2], 'to'
    or al, al
    jz .put
    mov word [si], 'Of'
    mov word [si+2], 'f '
    cmp al, 0xFF
    je .put
    xor ah, ah                  ; the port: 200h + 2 * pin
    shl ax, 1
    add ah, 2 + '0'             ; ...whose top digit is 2 or 3
    mov [si], ah
    mov ah, al
    mov cl, 4
    shr al, cl
    cmp al, 10                  ; a nibble -> its hex digit, the cmp/sbb/das
    sbb al, 0x69                ; idiom: exact on every 8086-class part (an
    das                         ; AAM with a base is not: a V20 takes 10)
    mov [si+1], al
    mov al, ah
    and al, 0x0F
    cmp al, 10
    sbb al, 0x69
    das
    mov ah, 'h'
    mov [si+2], ax
.put:
    mov byte [si+4], 0
    call cp_pty
    add dx, 3
    lea cx, [di+CPP_BX1 + 6]
    call cp_brun
    ; --- ...and the two cells
    mov byte [cp_darr_dn], 0    ; cp_sbuf's tail: nothing here is held
    call cp_pidx                ; AL = the index, AH = the length
    dec ah                      ; AH = the last index
    cmp al, 1                   ; up is dead at the top: CF = index < 1
    pushf
    cmp al, ah
    cmc                         ; down is dead at the end: CF = index >= last
    pushf
    call cp_pty
    mov bx, dx                  ; BX = y1
    add dx, CPP_BH - 1          ; DX = y2
    lea ax, [di+CPP_AX2]        ; DOWN first: its answer is on top
    lea cx, [di+CPP_AX2 + CP_DSW - 1]
    mov si, CP_TRI_DN
    popf
    call cp_arrcell
    sub ax, CPP_AX2 - CPP_AX1
    sub cx, CPP_AX2 - CPP_AX1
    xor si, si                  ; CP_TRI_UP
    popf
    call cp_arrcell
    call cp_penlive
    jmp kretm_si

; -----------------------------------------------------------------------------
; cp_port_click - a press inside the Ports view. CX/DX = pane-relative
;
; JUMPED TO from cp_drv_click, and it returns for it - neither banks
; anything, cp_item_click's bank being the page's (driver size pass 2).
;
; An arrow cell is a SELECTING site, the Floppy box's species (cp_ctl id 0):
; it steps on the PRESS, the way a scroll arrow does. At the end of its list
; a cell is greyed (SPEC.md 47 rule 3: a fact), and its press does nothing.
; -----------------------------------------------------------------------------
cp_port_click:
    mov ax, dx
    sub ax, CPP_R0Y
    jl .done
    mov bl, CPP_ROWH
    div bl                      ; AL = the row, AH = where in it
    cmp ah, CPP_BH
    jae .done
    cmp al, 1
    ja .done
    cbw
    xchg bx, ax                 ; BX = the row, for good (BH = 0: cp_ppin)
    xchg ax, cx                 ; AX = x
    sub ax, CPP_AX1
    jl .done
    mov cl, CPP_AX2 - CPP_AX1
    div cl                      ; AL = the cell, AH = where in it. AX is under
    cmp ah, CP_DSW              ; 63: x is pane-relative and CP_PRGT is 221
    jae .done
    cmp al, 1
    ja .done
    shl al, 1                   ; 0 up / 1 down -> -1 / +1
    dec ax
    xchg dx, ax                 ; DL = the step
    xor al, al
    call cp_ctl                 ; id 0: acts on the press only
    jc .done
    call cp_pidx                ; AL = where the pin is in the list, AH = its
    add al, dl                  ; length
    cmp al, ah
    jae .done                   ; off either end (-1 is FFh): greyed, nothing
    call cp_plist               ; SI = the list, in the image
    cbw
    add si, ax
    mov al, [cs:si]
    call cp_ppin                ; SI = the pin's byte in drv_cfg
    mov [si], al
    call cp_wdset               ; remembered on close (SPEC.md 31.8)
    call cp_pval
.done:                          ; NO BANK: cp_drv_click's caller's
    ret                         ; (cp_item_click) is the page's

; The pins each row steps through, in order. Network: the NE1000/NE2000
; jumper set, Auto first. MIDI: the MPU-401's usual bases, then Off - which
; makes the driver look nowhere, the one answer an AUTO search cannot give.
cp_pnl: db 0, 0x20, 0x40, 0x50, 0x60, 0x80, 0x90, 0xA0, 0xB0
CPP_NNL equ $ - cp_pnl          ; Auto 240h 280h 2A0h 2C0h 300h 320h 340h 360h
cp_pml: db 0, 0x80, 0x88, 0x90, 0x98, 0x99, 0x9A, 0x9B, 0xA0, 0xA8, 0xB0, 0xFF
CPP_NML equ $ - cp_pml          ; Auto 300h 310h 320h 330h 332h 334h 336h
                                ; 340h 350h 360h Off

CPS cp_s_dport, 'Ports'
CPS cp_s_dback, 'Back'
CPS cp_s_pnet,  'Network card:'
CPS cp_s_pmid,  'MIDI port:'
CPS cp_s_pnote, 'Auto tries the usual ports'

; -----------------------------------------------------------------------------
; cp_port_paint - the view, under the page's heading and its button
;
; JUMPED TO from cp_drv_paint, straight below, and it ends on that routine's
; kentm_si bank. The two labels first and then the rows from the bottom: the
; same pixels as row by row, which no two of them share.
; -----------------------------------------------------------------------------
cp_port_paint:
    call cp_blbl
    dw cp_s_pnet, CPP_LX, CPP_R0Y + 3
    call cp_lbl
    dw cp_s_pmid, CPP_LX, CPP_R0Y + CPP_ROWH + 3
    mov bx, 1                   ; BX = the row: 1 MIDI, then 0 network
.row:
    call cp_pty                 ; --- the value box's frame
    push bx
    mov bx, dx
    add dx, CPP_BH - 1
    lea ax, [di+CPP_BX1]
    lea cx, [di+CPP_BX2]
    call cp_penlive
    call KERNEL_SEG:cw_gfx_frame
    pop bx
    call cp_pval                ; ...what it holds and the cells that step it
    dec bx
    jns .row
    call cp_blbl
    dw cp_s_fcap, CP_PMX, CPP_CAPY
    call cp_lbl
    dw cp_s_pnote, CP_PMX, CPP_CAPY + 10
    ret

; -----------------------------------------------------------------------------
; cp_drv_paint - the page: heading, a checkbox row per driver, one caption
; in:  DI = pane left, BP = pane top; gfx lock held
; out: nothing (all registers preserved)
;
; A row's LABEL is the driver's name and its CAPTION is what its last load
; attempt answered - DRVE_OK reads 'Loaded', and every other value is the
; reason it is not (kernel/driver.inc's drv_errstr, the same strings the boot
; notice uses). That is the sw_avail idiom again: the box, the caption and
; the click all read one word, so they cannot disagree.
; -----------------------------------------------------------------------------
cp_drv_paint:
    call cp_drv_pbtn            ; the heading row's Ports / Back (31.15)
    cmp byte [cp_dview], 0
    jne cp_port_paint           ; ...and the view, in place of the list


    call cp_drv_mempar              ; ...and one bit for the whole page before
                                    ; any row is lettered: do the memory
                                    ; figures fit with their brackets
                                    ; (SPEC.md 31.6.2)

    mov bl, [cp_dtop]               ; BX = the drv_tab row, from the top of the
    xor bh, bh                      ; WINDOW rather than of the table
.row:
    push bx
    mov al, bl
    call cp_drvrow              ; BX = the drv_tab row
    cmp word [bx+DRVR_FILE], 0
    je .next                        ; an empty table row draws nothing
    mov si, [bx+DRVR_TITLE]         ; an offset into DRV_TITLES, in THIS
    add si, drvt_base               ; image (kernel size pass 14) - staged,
    call cp_stage                   ; as any image string font_run is handed
    pop ax
    push ax                         ; AX = the row index again
    push bx
    call cp_drv_rowy                ; DX = this row's glyph top
    lea cx, [di+CP_PLX]
    add dx, CP_PLDY
    call cp_run                                   ; the driver's name
    pop bx

    pop ax                          ; ...roughly what it costs to run, right of
    push ax                         ; the name on the name's own line
    call cp_drv_mem1                ; (SPEC.md 31.6.2). BX survives it, and the
                                    ; status call below still wants the row

    call drv_status_x                             ; ...and what it is doing right now
                                                  ; NEAR: the body is in this image
    pop ax
    push ax
    call cp_drv_rowy
    add dx, CP_DSTDY
    lea cx, [di+CP_PLX]
    call cp_run                                   ; no erase needed: cp_page has
                                                  ; just white-filled the pane
.next:
    pop bx
    inc bx
    call cp_drv_end
    cmp bl, al
    jb .row
    xor al, al                      ; ...and the two that move the window: the
    call cp_drv_arrowx              ; UP arrow, at the top of the column...
    mov al, 1
    call cp_drv_arrowx              ; ...and the DOWN one (cp_drv_arrows'
                                    ; body, written at its one caller; its
                                    ; closing black pen was cp_drv_box1's
                                    ; first act anyway - driver size pass 2)
    jmp cp_drv_boxes                ; every checkbox, from the live state.
                                    ; NO save caption: a failed write is said
                                    ; as a toast at the moment it fails
                                    ; (SPEC.md 59.6), so this page has nothing
                                    ; left to report from a previous session
%endif ; OS88_DRIVERS

; -----------------------------------------------------------------------------
; cp_drv_rowy - a driver row's glyph top (module internal)
; in:  AL = row index, BP = pane top
; out: DX = the absolute y of that row's checkbox
; clobbers: nothing else (flags)
;
; Two text lines per row, so the pitch is wider than the radio pages': the
; name sits on the glyph's own baseline and the reason 9px under it.
; -----------------------------------------------------------------------------
CP_DR0Y   equ 24                ; first driver row: glyph top
CP_DROWH  equ 26                ; row pitch
CP_DSTDY  equ CP_PLDY + 9       ; 11: the reason line, one text row under the
                                ; label - and EXACTLY the checkbox's last row,
                                ; because the box is CP_GW (12) tall from the
                                ; same origin. Its erase therefore starts at
                                ; CP_PLX and not at the pane margin: the two
                                ; share a scan line and only the x separation
                                ; keeps them apart (cp_drv_line1)
; The hit bands are DERIVED from DRV_MAX rather than enumerated, and that is
; a fix rather than tidiness: they were three constants describing exactly two
; rows (CP_DB0Y1/CP_DB0Y2/CP_DB1Y2), so the third driver row (the serial
; monitor, since retired - SPEC.md 58)
; drew, said what it was doing, and could not be clicked - a control that
; looks live and is not, which is SPEC.md 47 rule 4's failure arriving where
; rule 4 does not look because no predicate refuses anything. One band per
; row, one pitch tall, and cp_drv_click divides.
CP_DVIS   equ 4               ; ROWS THE PANE FITS, and it is not DRV_MAX
                              ; (SPEC.md 31.1.1). 26px of pitch from CP_DR0Y
                              ; in a 132px pane means a FIFTH row's glyphs
                              ; start at 128 and its reason line falls off the
                              ; bottom - and the panel cannot grow, because
                              ; CGA is 200 rows and wm_fit's ceiling is 155
                              ; against a frame that is already 151. So the
                              ; list scrolls, which is what SPEC.md 31.1 named
                              ; as the answer the first time a fifth driver
                              ; was wanted
CP_DBY1   equ CP_DR0Y - 4                       ; the first band's top
CP_DBYN   equ CP_DBY1 + CP_DROWH * CP_DVIS      ; ...and one past the last

; The two arrows, in a 14px column at the pane's right - the Disk window's
; scroll-bar width, because it is the same gesture. NO THUMB and no track:
; a thumb reports a POSITION IN A LIST, and a list of five rows showing four
; has one bit of position in it that the two arrows' greying already carries
; (SPEC.md 47 rule 1 - disabled is a FACT here, not a guess).
CP_DSW    equ 14
CP_DSX1   equ 200
CP_DSX2   equ CP_DSX1 + CP_DSW - 1
CP_DSAH   equ 14              ; each arrow cell is square
%ifdef OS88_DRIVERS
%if CPP_AX2 + CP_DSW > 221
  %error "ctrl: the Ports view's arrows run off the pane"
%endif
%endif

; The MEMORY COLUMN (SPEC.md 31.6.2): roughly what a driver holds while it is
; doing its job, on the name's own line and right of it. It is a compile-time
; figure out of drv_memk, so it is drawn by cp_drv_paint and by nothing else -
; a click cannot change it, and the click path stays at the two controls
; SPEC.md 31.6.1 costed.
;
; The 'K' is what the rows ALIGN ON rather than the string's end, so a row
; carrying the RAM disk's trailing '+' keeps its digits under everybody
; else's. Nothing is padded with spaces: the x is computed from the string's
; own length, because a blank cell costs the same ~900us as a lettered one
; (PERFORMANCE.md Part 2) and four of them a row is 3.6ms of the field
; machine's time to draw nothing.
CP_DMKX   equ 160             ; the 'K' cell's LEFT edge, pane-relative. 160 and not
                              ; 168: the RAM disk's trailing '+' pushes its
                              ; bracket to 191, and eight pixels off the
                              ; scroll arrows at CP_DSX1 reads as touching
                              ; them
CP_DMGAP  equ 8               ; the least air between the longest driver name
                              ; and the column's first glyph, below which
                              ; cp_drv_mempar takes the brackets off
CP_DMMAX  equ 14              ; cp_dmbuf: '(~' + 5 digits + '.5K+)' + NUL
                              ; is 13 (the half: SPEC.md 31.6.2, 50.2.1)
%if CP_DMKX + 8 * 3 > CP_DSX1
  %error "the driver memory column runs into the scroll arrows: 'K', '+' and ')'"
%endif

; The Drivers page's control ids (SPEC.md 13.8.3). A ROW is its table index
; plus one, so rows occupy 1..DRV_MAX and the arrows take the two above them -
; the id space is per PAGE, so nothing else has to be consulted.
CP_DIDUP  equ DRV_MAX + 1
CP_DIDDN  equ DRV_MAX + 2

%ifdef OS88_DRIVERS

cp_drv_rowy:
    push ax
    sub al, [cp_dtop]           ; ...THE VISIBLE POSITION of this table row.
                                ; Doing it here rather than at the call sites
                                ; is what let the list scroll without touching
                                ; one of them: every caller still names a
                                ; drv_tab row, which is the only index the
                                ; rest of the page has ever used
    mov ah, CP_DROWH
    mul ah                      ; 0..CP_DVIS-1 rows: a byte multiply is room
    add ax, CP_DR0Y
    add ax, bp
    xchg dx, ax
    pop ax
    ret

; cp_drv_end - AL = one past the last drv_tab row on screen: [cp_dtop] +
; CP_DVIS, or DRV_MAX where the table ends first. clobbers: AL, flags
cp_drv_end:
    mov al, [cp_dtop]
    add al, CP_DVIS
    cmp al, DRV_MAX
    jbe .r
    mov al, DRV_MAX
.r:
    ret


; -----------------------------------------------------------------------------
; cp_drv_mempar - is there room for the brackets? (SPEC.md 31.6.2)
; in:  nothing
; out: [cp_dmpar] = 1 = yes; all registers preserved
;
; Over the WHOLE table and not the four rows on screen, so the answer cannot
; change under a scroll: a column that gained brackets halfway down the list
; would read as two different columns. No drawing call and no disk - it is a
; walk of five rows and two string lengths, which is why it can afford to be
; recomputed on every paint rather than cached and invalidated.
;
; Today it always says yes: 'Hard Drive' is ten cells and ends at 102, and a
; bracketed three-digit figure starts at 136. It exists for the driver whose
; name is longer than that, and it answers ONE bit for the page rather than
; one per row for exactly that reason.
; -----------------------------------------------------------------------------
cp_drv_mempar:
    mov word [cp_dmnw], 0x0100  ; and [cp_dmdg] = 1: a one-digit figure at the
                                ; very least (adjacent in cp_sbuf's tail)
    xor bx, bx
.row:
    push bx
    mov al, bl
    call cp_drvrow              ; BX = the drv_tab row (AX preserved)
    cmp word [bx+DRVR_FILE], 0
    je .next                    ; an empty row names nothing and costs nothing
    mov si, [bx+DRVR_TITLE]
    add si, drvt_base           ; (DRV_TITLES, this image's: `cs:`)
    xor cx, cx
.name:
    cmp byte [cs:si], 0         ; the font is a fixed 8x8 (font_width), so a
    je .named                   ; length IS a width and there is no thunk to
    inc si                      ; reach for
    inc cx
    jmp short .name
.named:
    cmp cl, [cp_dmnw]
    jbe .num
    mov [cp_dmnw], cl
.num:
    pop ax                      ; the ROW INDEX again, for drv_memk
    push ax
    call cpg_drvmem             ; (the wide face's: AX = the word, BX kept)
    and ah, 0x7F                ; DRVM_PLUS is a flag, not a digit
    or ax, ax
    jz .next                    ; a row with no figure at all
    mov si, 10
    xor cx, cx
    shr ax, 1                   ; HALF-KB (SPEC.md 31.6.2): whole KB, and a
    jnc .dig                    ; '.5' is two more cells
    inc cx
    inc cx
.dig:
    xor dx, dx
    div si
    inc cx
    or ax, ax
    jnz .dig
    cmp cl, [cp_dmdg]
    jbe .next
    mov [cp_dmdg], cl
.next:
    pop bx
    inc bx
    cmp bx, DRV_MAX
    jb .row

    ; A BRACKETED field starts (digits + 2) cells left of CP_DMKX - '(' and
    ; '~' in front of the digits - and the longest name ends CP_DMGAP short
    ; of it at the most: 8 * (names + digits + 2) <= CP_DMKX - CP_PLX -
    ; CP_DMGAP, all of it in whole CELLS, so one sum and one compare.
    ; Without the brackets the field is two cells narrower, and the digits
    ; still align on the 'K'
    mov al, [cp_dmnw]
    add al, [cp_dmdg]
    cmp al, (CP_DMKX - CP_PLX - CP_DMGAP) / 8 - 2 + 1
    sbb al, al                  ; 0xFF when it fits...
    neg al                      ; ...and so 1, else 0
    mov [cp_dmpar], al
    ret                         ; NO BANK: its one caller is cp_drv_paint, a
                                ; page proc, which reads only DI/BP after it
                                ; (driver size pass 2)

; -----------------------------------------------------------------------------
; cp_drv_memstr - one drv_memk word as text (module internal)
; in:  AX = the drv_memk word, [cp_dmpar]
; out: cp_dmbuf = the NUL string, [cp_dmkc] = cells up to and including the
;      'K'; all registers preserved
;
; '(~34K)', or '~34K' where cp_drv_mempar found no room, or '(~21K+)' for the
; RAM disk - whose store is the USER's number and is shown where it is chosen
; (SPEC.md 62.9.10.1), so its row prices the driver and says '+' for the rest.
; -----------------------------------------------------------------------------
cp_drv_memstr:
    call kentm_bp
    mov [cp_dmplus], ah         ; the flag rides bit 15, out of the way of the
    and ah, 0x7F                ; divide below
    mov di, cp_dmbuf
    cmp byte [cp_dmpar], 0
    je .tilde
    mov byte [di], '('
    inc di
.tilde:
    mov byte [di], '~'          ; SPEC.md 31.6.2: the figure is the SHAPE of
    inc di                      ; the cost and not a reading
    shr ax, 1                   ; ...counted in HALF-KB, because an image is
    sbb si, si                  ; claimed to 512 bytes (50.2.1): SI = -1 for
                                ; a half, which is a '.5' before the 'K'
    mov bp, fm_utoa             ; the figure in decimal: the KERNEL's
    call COLD_SEG:wm_cbd        ; formatter (a zero still emits one '0'),
                                ; DI past it - and on the NUL it leaves, which
                                ; the tail below writes over. SI kept.
                                ; fm_utoa is a `.cold` near proc, so the door
                                ; is wm_cbd's `call bp` in COLD_SEG, as
                                ; FORMAT.DRV reaches it (diskw.inc) - NOT
                                ; sd_disp, whose `call bp` runs in KERNEL_SEG
                                ; and so jumped to KERNEL_SEG:fm_utoa, the
                                ; middle of nothing: the Drivers page hung
                                ; the machine on every adapter
    or si, si
    jz .whole
    mov word [di], '.5'
    inc di
    inc di
.whole:
    mov byte [di], 'K'
    inc di
    mov cx, di
    sub cx, cp_dmbuf            ; ...the alignment column, banked before the
    mov [cp_dmkc], cl           ; two that may follow it
    test byte [cp_dmplus], 0x80
    jz .close
    mov byte [di], '+'
    inc di
.close:
    cmp byte [cp_dmpar], 0
    je .term
    mov byte [di], ')'
    inc di
.term:
    mov byte [di], 0
    jmp kretm_bp

; -----------------------------------------------------------------------------
; cp_drv_mem1 - one driver row's memory column (SPEC.md 31.6.2)
; in:  AL = row index, DI = pane left, BP = pane top; gfx lock held
; out: nothing (all registers preserved; leaves [gfx_color] = CBLACK)
;
; Called from cp_drv_paint's row loop and from nowhere else. The figure is a
; constant, so a load or an unload cannot change it and cp_drv_click still
; redraws exactly the checkbox and the reason line (SPEC.md 31.6.1) - which is
; the whole reason this can be five or six glyph cells without showing up in
; the click budget.
; -----------------------------------------------------------------------------
cp_drv_mem1:
    call kentm_si                ; KENT: push ax..si
    push ax
    call cpg_drvmem             ; (the wide face's: AX = the word)
    xchg bx, ax
    pop ax                      ; AL = the row again
    or bx, bx
    jz .out                     ; a row with no figure says nothing rather
                                ; than '~0K'
    call cp_drv_rowy            ; DX = this row's glyph top (AL = the row)
    add dx, CP_PLDY             ; ...and the NAME's baseline: this is a column
                                ; on that line, not a second caption
    mov ax, bx
    call cp_drv_memstr
    mov al, [cp_dmkc]
    mov ah, 8
    mul ah                      ; the cells up to the 'K', in pixels...
    mov cx, CP_DMKX + 8
    sub cx, ax                  ; ...so every row's 'K' lands on one column
    add cx, di
    mov si, cp_dmbuf
    call cp_brun
.out:
    jmp kretm_si

; -----------------------------------------------------------------------------
; cp_drv_box1 - one driver row's checkbox, drawn from the live table
; in:  AL = row index, DI = pane left, BP = pane top; gfx lock held
; out: nothing (all registers preserved; leaves [gfx_color] = CBLACK)
;
; The box tracks DRVR_SEG - what is LOADED - and not DRVR_WANT, which is only
; what the settings file asks for. A driver the user enabled on a machine with
; no card is unchecked, and its caption says why.
;
; Per ROW because a click changes one, and os88ui_glyph is not cheap: since
; SPEC.md 13.15.1 it is a white 12x12 fill and then three to eight more, and
; it MEASURES 4.3-6.4 ms of the field machine's time
; (docs/reports/GLYPH-AND-LINE-COST-2026-09-10.md, on a Hercules 5150). The
; ~35-50ms that stood here was 44-64 gfx_pixel calls at PERFORMANCE.md Part
; 2's ~756us - which was the CLIPPED fallback's cost and never the normal
; path's. Redrawn unconditionally it is also a double-draw flash on a control
; that did not change.
; -----------------------------------------------------------------------------
cp_drv_box1:
    call kentm_si                ; KENT: push ax..si
    call cp_black                   ; kept for the EMPTY-row path only: that
                                    ; one draws nothing, so os88ui_glyph never
                                    ; runs and the documented pen would not
                                    ; hold. On the drawn path the control
                                    ; leaves it live by itself
    call cp_drvrow              ; AL survives (drv_row preserves AX)
    cmp word [bx+DRVR_FILE], 0
    je .out                         ; an empty table row is not a control
    call cp_drv_rowy                ; DX = this row's glyph top - taken BEFORE
                                    ; AX becomes the glyph's argument, because
                                    ; both want AL (the row index)
%ifdef KERN_BIG
    mov ah, al                      ; ...and the row is this control's ID
    inc ah                          ; (SPEC.md 13.8.3), one per driver ROW,
%endif                              ; 1-based
    lea cx, [di+CP_PGX]
    cmp word [bx+DRVR_SEG], 0       ; AH = 0 to the glyph: a driver row never
%ifdef KERN_BIG                     ; greys - what it cannot do, its caption
    mov bh, ah                      ; says
%endif
    call cp_chk
.out:
    jmp kretm_si

; -----------------------------------------------------------------------------
; cp_drv_boxes - every driver row's checkbox (the page's own paint)
; in:  DI = pane left, BP = pane top; gfx lock held
; out: nothing (all registers preserved; leaves [gfx_color] = CBLACK)
; -----------------------------------------------------------------------------
cp_drv_boxes:
    push ax
    push bx
    mov bl, [cp_dtop]
.row:
    mov al, bl
    call cp_drv_box1
    inc bx
    call cp_drv_end
    cmp bl, al
    jb .row
    pop bx
    pop ax
    ret

%ifdef KERN_BIG
; -----------------------------------------------------------------------------
; cp_drv_pbtn - the heading row's button: 'Ports' on the list, 'Back' on the
; view. in: DI = pane left, BP = pane top. Registers preserved but BX (a
; CPBTN painter's: cp_btni's fields' address)
; -----------------------------------------------------------------------------
cp_drv_pbtn:
    cmp byte [cp_dview], 0
    je .port
    CPBTN CPD_PBX1, CPD_PBY1, CPD_PBX2, CPD_PBY2, cp_s_dback, CP_DIDPORT
.port:
    CPBTN CPD_PBX1, CPD_PBY1, CPD_PBX2, CPD_PBY2, cp_s_dport, CP_DIDPORT

; -----------------------------------------------------------------------------
; cp_drv_ctl1 - redraw the ONE control the down state moved to or from
; in:  AL = a control id on this page (0 = none), DI/BP = pane origin; lock held
; out: nothing (all registers preserved)
;
; The Drivers page's half of cp_ctlpaint (SPEC.md 31.1.2). Every other page
; redraws its whole control set on both edges of a press, which is affordable
; where a page has three or four of them and is not here: a row's checkbox is
; os88ui_glyph, a measured 4.3-6.4 ms of the field machine's time, and it
; WHITE-FILLS its
; box before it draws a pixel - so redrawing the four that did not change is
; a visible blink of the whole list. Pressing an ARROW redrew all four and not
; the arrow, which is the reported defect in one sentence: two flashes of the
; list, and then the scroll.
;
; A row id can only ever be one that is on screen - cp_drv_click assigns them
; from the bands it hit, and cp_onup_x takes the down state OFF before
; anything acts, so [cp_dtop] cannot move under a held row.
; -----------------------------------------------------------------------------
cp_drv_ctl1:
    cmp al, CP_DIDPORT
    je cp_drv_pbtn              ; the Ports / Back button above the rows: its
                                ; painter keeps every register but BX, which
                                ; cp_ctlgroup banks
    push ax
    or al, al
    jz .out                     ; nothing was down, or nothing is: the common
                                ; half of every edge
    cmp al, DRV_MAX
    ja .arrow
    dec al                      ; ids are 1-based: row 0 is id 1
    call cp_drv_box1
    jmp short .out
.arrow:
    sub al, CP_DIDUP            ; ...and the two above the rows are the arrows,
    call cp_drv_arrowx          ; in cp_drv_arrow1's own 0 = up / 1 = down
.out:
    pop ax
    ret
%endif

; -----------------------------------------------------------------------------
; THE TWO ARROWS that move the window over drv_tab (SPEC.md 31.1.1) - drawn
; by cp_drv_paint, one cp_drv_arrowx each (they were cp_drv_arrows):
;
; GREYED AT THE ENDS, and that is SPEC.md 47 rule 3's `grey a FACT`: at the
; top of the list there is nothing above, which the panel knows for certain
; rather than having to try. Rule 1 is what makes it visible on the machine
; this OS is for - cw_gfx_pen_cf sets CDGRAY and [gfx_dis] together, so on a
; 1bpp adapter the arrow dithers instead of coming out solid black and
; identical to a live one.
; -----------------------------------------------------------------------------
; --- cp_drv_arrowx - one arrow, greyed or not by its own end stop -----------
; in:  AL = 0 up / 1 down, DI/BP = pane origin; gfx lock held
; out: nothing (all registers preserved)
cp_drv_arrowx:
    call cp_drv_arrowok             ; CF straight into the pen (below)
    jmp cp_drv_arrow1

; --- cp_drv_arrowok - may arrow AL be used? (module internal) ---------------
; in:  AL = 0 up / 1 down
; out: CF = 0 live, CF = 1 disabled; every register preserved
;
; **CF = 0 IS LIVE AND CF = 1 IS DISABLED**, which is gfx_pen_cf's documented
; contract and the shape every greying predicate in the tree answers in
; (cp_snd_rowok two pages up: `.yes: clc`). This had the two backwards, under a
; comment asserting the opposite of that routine's own header - so the greying
; was exactly INVERTED: the up arrow dithered once you had scrolled DOWN (the
; one moment it is usable) and the down arrow dithered at the top. It reads as
; a scroll bar that greys the wrong end, and it was reported off a Hercules
; because that is where a dithered glyph is unmistakable - it was equally wrong
; on VGA, where CDGRAY against black is a subtler lie. SPEC.md 47's rule about
; looking at 1bpp, earning its keep on a control the rule's own author wrote.
;
; ONE PREDICATE FOR THE GREYING AND THE REFUSAL (SPEC.md 47 rule 2), which is
; what it was not: cp_drv_click carried its own copy of both end stops, so the
; drawn arrow and the click that arrow refuses answered two questions that
; only happened to agree.
cp_drv_arrowok:
    push ax
    or al, al
    jnz .dn
    cmp byte [cp_dtop], 1           ; CF = 1 at the top: nothing above to
    pop ax                          ; scroll to
    ret
.dn:
    call cp_drv_end
    cmp al, DRV_MAX                 ; CF = 1 while a row is still below...
    cmc                             ; ...which is the LIVE answer, so flipped
    pop ax
    ret

; --- cp_drv_arrow1 - AL = 0 up / 1 down, CF = 1 if it can be used -----------
; in:  DI = pane left, BP = pane top; gfx lock held
; out: nothing (all registers preserved)
;
; THE DIRECTION IS CHOSEN BEFORE THE PEN IS SET, inside a pushf/popf, because
; cw_gfx_pen_cf reads CF and `or al, al` writes it. That is the whole reason
; this routine is shaped the way it is rather than testing AL where it reads.
cp_drv_arrow1:
    call kentm_si                ; KENT: push ax..si
    pushf                           ; ...CF is the ARGUMENT, and the branch
    xor si, si                      ; below spends it (CP_TRI_UP)
    mov dx, CP_DBY1
    or al, al
    jz .have
    mov si, CP_TRI_DN
    mov dx, CP_DBYN - CP_DSAH
.have:
%ifdef KERN_BIG
    push ax                         ; IS THIS THE ARROW BEING HELD? (SPEC.md
    add al, CP_DIDUP                ; 13.8.3) - asked here, with CF still safe
    sub al, [cp_down]               ; on the stack. The id IS the direction:
    cmp al, 1                       ; up is CP_DIDUP and down the one above
    sbb al, al                      ; it, so AL = 0 exactly when it is the one
    mov [cp_darr_dn], al            ; down: FFh held, 0 not (cp_isdown's
    pop ax                          ; question, answered as a byte)
%endif
    add dx, bp
    mov bx, dx                      ; BX = y1
    add dx, CP_DSAH - 1             ; DX = y2
    lea ax, [di+CP_DSX1]
    lea cx, [di+CP_DSX2]
    popf
    call cp_arrcell
    jmp kretm_si

; --- cp_drv_arrfill - the cell's interior, so an arrow is IDEMPOTENT --------
; in:  AX/BX/CX/DX = the cell; gfx lock held
; out: nothing (all registers preserved; leaves the pen LIVE)
;
; The cell used to be a frame and a triangle drawn onto whatever was there,
; which is sound only while the only thing that ever draws it is a repaint of
; a pane that was just erased white. A DOWN state is not that: the black has
; to come off again at the release, and the erase is the only thing that takes
; it off.
;
; The pen is set here rather than inherited, and it is the LIVE one on both
; branches: a greyed arrow's dither belongs to its outline and its triangle,
; not to the paper behind them - inheriting cw_gfx_pen_cf's [gfx_dis] would
; dither the background itself.
cp_drv_arrfill:
    call kentm_si
    inc ax                          ; ...inside the frame, which is drawn after
    inc bx
    dec cx
    dec dx
    call cp_penlive
%ifdef KERN_BIG
    cmp byte [cp_darr_dn], 0
    jne .go                         ; held: CBLACK, which pen_live just set
%endif
    mov byte [gfx_color], CWHITE    ; ...otherwise the pane's own background
.go:
    call cp_fill
    jmp kretm_si

; --- cp_arrcell - ONE arrow cell, whole: interior, frame and triangle ------
; in:  AX/BX/CX/DX = the cell, SI = CP_TRI_UP or CP_TRI_DN, CF = 1 greyed,
;      [cp_darr_dn] set (non-zero = drawn held); gfx lock held
; out: nothing (all registers preserved; the pen is left as the triangle had
;      it, so a caller that letters next calls cp_penlive)
;
; The tail four arrow drawers spelt out each - the Drivers page's two, the
; item list's and the Ports view's (kernel size pass 12). FALLS INTO
; cp_drv_tri, which is why it sits here.
cp_arrcell:
    pushf                           ; CF is the pen's: the fill spends flags
    call cp_drv_arrfill             ; ...the interior, BEFORE the pen is set
    popf
    call cp_pencf                   ; the pen AND the disabled flag together
    call KERNEL_SEG:cw_gfx_frame
%ifdef KERN_BIG
    cmp byte [cp_darr_dn], 0
    je cp_drv_tri
    mov byte [gfx_color], CWHITE    ; held: the triangle is the hole in the
%endif                              ; black, the way os88ui_btn's label is.
                                    ; The rect is still in AX/BX/CX/DX: a
                                    ; kernel primitive preserves everything
                                    ; it does not document (SPEC.md 1)

; --- cp_drv_tri - the triangle inside an arrow cell -------------------------
; in:  AX/BX/CX/DX = the cell, SI = CP_TRI_UP or CP_TRI_DN; pen already set
;      by the caller
;
; Four scan lines drawn as FILLS, because a gfx_fill with y1 = y2 IS an hline
; and one primitive is one thing to keep right. Up and down are ONE loop: row
; r's half-width is r XOR the mask in SI's high byte (0 up, 3 down), and SI's
; low byte is r itself - so the table it used to read, and the byte of memory
; its counter lived in, are both gone (kernel size pass 8).
CP_TRI_UP equ 0
CP_TRI_DN equ 0x0300
cp_drv_tri:
    call kentm_bp
    mov di, ax
    add di, CP_DSW / 2              ; DI = the cell's centre column
    add bx, 4                       ; ...and the triangle's first row
.row:
    mov ax, si
    xor al, ah                      ; AL = r, or 3 - r
    xor ah, ah
    mov cx, di
    add cx, ax                      ; CX = x2
    mov dx, di
    sub dx, ax
    mov ax, dx                      ; AX = x1
    mov dx, bx                      ; DX = y2 = y1
    call cp_fill
    inc si
    inc bx
    test si, 4                      ; four rows: r runs 0..3
    jz .row
    jmp kretm_bp

%endif ; OS88_DRIVERS
section .text                   ; DATA, so out of the on-demand image and back
                                ; to the kernel segment (SPEC.md 2.8: a
                                ; module's data stays in .text, and
                                ; os88ovlchk.py refuses it here otherwise -
                                ; which is what caught this one)
; cp_darr_dn - is the arrow being drawn the one HELD? In memory for
; the UI task's one-user reason, and because CF is already this routine's argument
; and AL its direction. It is a byte of cp_sbuf's tail now (see there).
; --- the memory column's scratch (SPEC.md 31.6.2) ---------------------------
; In memory rather than in registers: the panel runs on
; the UI task under the gfx lock, so a scratch byte here has exactly one user
; at a time - and cp_drv_memstr has a divide, which spends DX:AX, and a digit
; stack, which spends CX.
; cp_dmbuf - the figure as text, built per row - and cp_dmkc, the cells in
; it up to AND INCLUDING the 'K' (what cp_drv_mem1 aligns on), and cp_dmplus,
; DRVM_PLUS parked out of AX for the divide, are cp_sbuf and its tail now.
%ifdef OS88_DRIVERS
cp_dmpar:    db 1               ; 1 = there is room for the brackets, decided
                                ; once per paint by cp_drv_mempar and the same
                                ; for every row on the page
%endif
; cp_dmnw/cp_dmdg - its two working maxima, in 8px cells: the longest name
; in drv_tab, and the most digits any drv_memk figure needs - are cp_sbuf's
; tail (below): cp_drv_mempar is their only reader and stages nothing.

section .bss                    ; ...and the one piece of ctrl.inc's data with
                                ; no resting value: a scratch buffer belongs
                                ; in .bss, where it costs the kernel image on
                                ; disk nothing at all
cp_sbuf:     resb CP_SBUF       ; cp_stage's landing ground - ONE string at a
                                ; time. Every site stages and then draws
                                ; before the next stage, and the panel runs on
                                ; the UI task under the gfx lock, so it has
                                ; exactly one user at a time (cp_dmbuf below
                                ; is the same argument for the Drivers page's
                                ; figure, and the two are never live together
                                ; only because that page has no staged string)
; ...AND FIVE SCRATCH BYTES BESIDE IT, for the same one-user argument
; (kernel size pass 8, -16 resident). Each is live only INSIDE one routine
; with no stage in it: the Drivers page's figure is composed and drawn by
; cp_drv_mem1 without a stage between (cp_dmbuf/cp_dmkc/cp_dmplus - a staged
; string is always drawn before the next routine runs), and the arrow's
; held flag lives across cp_drv_arrow1 alone. cp_dmpar/cp_dmnw/cp_dmdg are NOT here: they persist
; across a whole Drivers page paint, which stages.
cp_dmbuf     equ cp_sbuf
cp_dmkc      equ cp_sbuf + CP_DMMAX
cp_dmplus    equ cp_sbuf + CP_DMMAX + 1
cp_darr_dn   equ cp_sbuf + CP_DMMAX + 2
cp_dmnw      equ cp_sbuf + CP_DMMAX + 3  ; ...and cp_drv_mempar's two maxima,
cp_dmdg      equ cp_sbuf + CP_DMMAX + 4  ; live across that routine alone
%if CP_DMMAX + 5 > CP_SBUF
%error "ctrl: the Drivers page's scratch no longer fits cp_sbuf's tail"
%endif
section .text

section .modu                   ; ...and back to the panel's image

%ifdef OS88_DRIVERS
; --- cp_drv_pane - repaint the whole Drivers pane, after a SCROLL -----------
; in:  DI = PANE left, BP = pane top; gfx lock held
;
; A scroll moves every row, so this is the one gesture on this page that is
; honestly a whole-pane repaint - everything else here redraws the one control
; it changed (cp_drv_box1/cp_drv_line1), because a redraw of a control that
; did not move is PERFORMANCE.md's double-draw flash.
;
; cp_page wants the CONTENT origin, one pane back - the same adjustment
; cp_drv_click already makes to reach cp_list.
cp_drv_pane:
    push di
    sub di, CP_RX
    call cp_page
    pop di
    ret

; -----------------------------------------------------------------------------
; cp_drv_click - a click inside the Drivers page (SPEC.md 51.3)
;
; in:  DI = pane left, BP = pane top, CX = pane-relative x (ignored),
;      DX = pane-relative y; gfx lock held by the caller
; out: nothing
; clobbers: nothing (flags only)
;
; The click LOADS OR UNLOADS ON THE SPOT, so the page never shows a promise
; about the next boot. It does NOT write SYSTEM.CFG - it marks [cp_wdirty]
; like every other page and the close spends it (SPEC.md 31.8). This page is
; the one that most looks like it should be the exception, and is not: the
; driver is already up or already down by the time the box is redrawn, and
; what waits is only the record of having asked for it.
;
; A load that finds no disk or no card leaves the box clear with the reason
; under it. A settings write that cannot reach the disk is said as a toast
; when the panel closes (SPEC.md 59.6) - while the driver it loaded stays
; loaded, which is the honest split: the two are genuinely separate outcomes.
;
; A load does floppy I/O with the gfx lock held. That is the same bargain
; every other file operation in this OS makes (SPEC.md 18.4): the cursor
; freezes for the length of the read, and the alternative - dropping the lock
; inside a click handler - is not one the window manager offers.
; -----------------------------------------------------------------------------
cp_drv_click:
    cmp dx, CPD_PBY2            ; --- the heading row's button (SPEC.md
    jg .nopb                    ; 31.15). Off it, the press goes on down: the
    cmp dx, CPD_PBY1            ; up arrow's band reaches into this row
    jl .nopb
    mov ax, cx                  ; x - CPD_PBX1 UNSIGNED past the width is
    sub ax, CPD_PBX1            ; either edge: left of it wraps to a huge
    cmp ax, CPD_PBX2 - CPD_PBX1 ; number, so one compare is both of the
    ja .nopb                    ; signed pair
    mov al, CP_DIDPORT          ; a control: identify on the press, act on the
    call cp_ctl                 ; release (SPEC.md 13.8.3)
    jc .donej
    xor byte [cp_dview], 1      ; the list <-> the Ports view
    jmp cp_drv_pane             ; ...and the whole pane: it is another view
.nopb:
    cmp byte [cp_dview], 0
    je .list
    jmp cp_port_click           ; the view's own arrows
.list:

    cmp cx, CP_DSX1             ; ...THE ARROWS FIRST, because they share the
    jb .rows                    ; rows' y bands and only x separates them
    cmp cx, CP_DSX2
    ja .rows
    cmp dx, CP_DBY1 + CP_DSAH
    jb .up
    cmp dx, CP_DBYN - CP_DSAH
    jae .down
.donej:                         ; ...and the three refusals below: an 8086 has
    ret                         ; between the two: there is no track to click.
                                ; NO BANK: cp_item_click's is the page's
                                ; (driver size pass 2)
.up:
    xor al, al                  ; ...in cp_drv_arrow1's own 0 = up / 1 = down,
    jmp short .arrow            ; so the refusal below and the greying are one
.down:                          ; question asked once (SPEC.md 47 rule 2)
    mov al, 1
.arrow:
    call cp_drv_arrowok
    jc .donej                   ; at that end: the arrow is already drawn
                                ; dithered and says so, so a refused click on
                                ; it says nothing more (SPEC.md 47 rule 5).
                                ; **AHEAD of cp_ctl, deliberately**: a control
                                ; that will refuse must not arm, or the press
                                ; draws it held and SPEC.md 13.8's "disabled
                                ; outranks down" is broken by this page
%ifdef KERN_BIG
    add al, CP_DIDUP            ; **THEY ARE CONTROLS, AND THIS LADDER RUNS
    call cp_ctl                 ; TWICE** (SPEC.md 13.8.3): once at the press
    jc .donej                   ; to IDENTIFY and once at the release to act.
    sub al, CP_DIDUP            ; Without an id the scroll happened on both
%endif                          ; passes and one click moved the list by two -
                                ; which is what a merge does to a branch that
                                ; grew a scrolling list while the trunk grew
                                ; press-and-release
    shl al, 1                   ; 0 up / 1 down -> -1 / +1
    dec ax
    add [cp_dtop], al
    jmp cp_drv_pane             ; the whole pane: every row moved

.rows:
    mov ax, dx                  ; which band, by division rather than by a
    sub ax, CP_DBY1             ; constant per row: DRV_MAX has changed twice
    js .donej                   ; and a hand-written ladder does not follow it
    mov bl, CP_DROWH            ; (a pane is 132 rows: a byte divide)
    div bl                      ; AL = the visible row, AH = where in it
    cmp al, CP_DVIS
    jae .done                   ; past the last band the pane shows
    add al, [cp_dtop]           ; ...and THEN into the table (SPEC.md 31.1.1)
    xor ah, ah
    cmp al, DRV_MAX
    jae .done
    call cp_drvrow              ; BX = the row, from here to the end: drv_row,
    cmp word [bx+DRVR_FILE], 0  ; cp_ctl and drv_unload all preserve it
    je .done                    ; an empty table row is not a control
%ifdef KERN_BIG
    call cp_ctli                ; one id per driver ROW (SPEC.md 13.8.3)
    jc .done
%endif

    call cp_drv_tog             ; the row's state change (below)
    push di                     ; a driver that came up or went down may own
    sub di, CP_RX               ; a PAGE, so the item list changed too and
    call cp_list                ; not just this pane (SPEC.md 31.9). cp_list
    pop di                      ; wants the CONTENT origin, one pane back -
                                ; and keeps BP (its own bank, or cp_wlist's)
.redraw:                        ; AL is still the clicked row - drv_load,
                                ; drv_unload, drv_row and cp_list all preserve
                                ; AX - and one row is all that changed: a load
                                ; or an unload touches its own drv_tab row and
                                ; no other, so redrawing the rest is a
                                ; double-draw flash on controls that did not
                                ; move. (There is no save caption to redraw:
                                ; a failed write is a toast at the close,
                                ; SPEC.md 59.6.)
    call cp_drv_box1
    call cp_drv_line1
.done:
    ret

; -----------------------------------------------------------------------------
; cp_drv_tog / cp_drv_off / cp_drv_on - one drv_tab row's state change, with
; nothing drawn but the whole screen when VESA.DRV goes (SPEC.md 31.6, 135.4)
; in:  BX = the row (cp_drvrow); gfx lock held
; out: nothing; AX and BX preserved (cdl_load, drv_unload and cp_wdset keep
;      them, and cp_drv_click redraws the row from AL afterwards)
;
; cp_drv_tog is the page's click: up -> down; down and wanted -> not wanted
; (the boot tried and failed - no card, no disk - and on a machine where that
; is permanent this is the only gesture there is for "stop asking"); down and
; not wanted -> wanted, and loaded. cp_drv_off and cp_drv_on are its halves,
; which the wide face asks for by name (CPG_DRVOFF, CPG_DRVON). Every path is
; an ANSWER (DRVR_ANS, SPEC.md 51.5.4) and owes SYSTEM.CFG at the close.
; -----------------------------------------------------------------------------
cp_drv_tog:
    cmp word [bx+DRVR_SEG], 0
    jne cp_drv_off
    cmp byte [bx+DRVR_WANT], 0
    je cp_drv_on
cp_drv_off:
    cmp word [bx+DRVR_SEG], 0
    je .off
%ifdef VID_EXT
    cmp bx, vesa_row            ; VESA.DRV IS THE RENDERER (SPEC.md 120.4): the
    jne .novx                   ; desktop goes back onto the VGA BEFORE the
    push ax                     ; image that was drawing it is freed, and this
    cmp byte [vid_kind], VID_VESA   ; page is the one caller that can detach
    jne .vx1                    ; it - when the PRIMARY is the packed one
    mov al, VID_VGA             ; (IN THIS IMAGE, KSW_SECT). Not otherwise: a
    CPXF vid_switch             ; Hercules primary stays the primary
    call cp_repost              ; ...and the whole screen is a new shape
    jmp short .vxd
.vx1:                           ; ...whose OTHER display may be the packed one
    and byte [vid_avail], ~VID_A_VESA & 0FFh    ; (SPEC.md 120.22): the bit
    call cp_vx_rearr            ; out first, so the arrangement brings display
.vxd:                           ; 1 back as mode 12h - and only then the image
    pop ax                      ; that was drawing it goes (the detach clears
.novx:                          ; the bit again, harmlessly)
%endif
    CPXC drv_unload_x           ; it is up: take it down...
.off:                           ; ...and nothing failed - it was turned off.
    mov byte [bx+DRVR_WANT], 0  ; Without this the boot notice could not be
    mov byte [bx+DRVR_ERR], DRVE_OK ; silenced at all, because retrying re-set
    jmp short cp_drv_ans        ; the want on every click; clicking AGAIN
                                ; retries the load, so nothing is lost
cp_drv_on:
    mov byte [bx+DRVR_WANT], 1  ; wanted first, so a failed load still
                                ; persists the intent: put the disk in and
    call cdl_load               ; the next boot picks it up
%ifdef VID_EXT
    jc cp_drv_ans
    cmp bx, vesa_row            ; VESA.DRV IS ATTACHED NOW, NOT AT THE NEXT
    jne cp_drv_ans              ; BOOT (SPEC.md 120.14; kern_mega's arm is
    call cp_vx_attach           ; 120.21): the row stops at drv_check, so
    jc cp_drv_ans               ; nothing else would
    call cp_vx_rearr            ; ...and a Hercules primary's OTHER display
                                ; becomes the packed one NOW (SPEC.md 120.22)
    call cp_vx_mig              ; ...and a VE byte it fell back from (120.28.3)
%endif
cp_drv_ans:
    mov byte [bx+DRVR_ANS], 1   ; a click is an ANSWER, on or off: from here
                                ; the file keeps this row's want and no sniff
                                ; second-guesses it (SPEC.md 51.5.4)
    jmp cp_wdset                ; ...and SYSTEM.CFG is OWED, not written: the
                                ; close pays it (SPEC.md 31.8)

%ifdef VID_EXT
; CP_VX_FSX - vx_boot_x's VXV_FSX ASK at run time (SPEC.md 120.16, 120.14): the
; attach lights VID_A_VBE8 when the driver has FSXM_VBE8's record, as the boot
; does, so id 9 is offered the moment the tick lights VID_A_VESA and not at the
; next boot; the detach clears both. In: BX = vesa_row. Out: BX = vesa_row, BP
; spent; AX, CX spent (cp_vx_attach has saved them). Written in at
; cp_vx_attach's one site on each arm (it was a routine with one caller per
; kernel: -4, size pass vsp1)
%macro CP_VX_FSX 0
    mov bp, [bx+DRVR_ENT]
    xor cx, cx                  ; CL = 0 ASKS, sets nothing
    mov al, VXV_FSX
    CPXC drv_call
    mov bx, vesa_row            ; (kept, as the boot does: the callee is only asked to)
    jc %%a
    or byte [vid_avail], VID_A_VBE8
%%a:
%endmacro
; CP_VX_RM - cp_vx_attach's REAL-MODE steps: kern_big's whole arm, and
; kern_mega's when the machine never left real mode (a No-PM refusal, SPEC.md
; 120.21.6), where MEGA_SEL_CODE is a paragraph and not a selector. In: BX =
; vesa_row, kentm_bp's bank and ES pushed. Out: to .out attached, or to the
; arm's .refuse. Written in at each arm's one site (CTRL.DRV's bytes only)
%macro CP_VX_RM 0
    mov bp, [bx+DRVR_ENT]
    mov cl, [drv_cfg+CFG_VE]
    mov ax, (VX_ABI_VER << 8) | DRVV_ATTACH
    CPXC drv_call               ; SI = the VXS_* table in the driver's segment
    mov bx, vesa_row            ; (before the jc: .refuse wants it too)
    jc .refuse
    mov es, [bx+DRVR_SEG]
    mov ax, [es:si+VXS_ENT]
    mov [vx_ep], ax
    mov [vx_ep+2], es
    mov al, [es:si+VXS_BPP]
    xor ah, ah
    mov [vx_bpp], ax
    push ds
    pop es                      ; ES = KERNEL_SEG for the verb (SPEC.md 51.2)
    mov bp, [bx+DRVR_ENT]
    mov si, cp_vx_blk
    mov dx, cs                  ; the driver copies the words before it returns
    mov al, VXV_INIT
    CPXC drv_call
    mov bx, vesa_row
    jc .refuse
    CP_VX_FSX                   ; FSXM_VBE8's fact, as vx_boot_x asks it (120.16)
    or byte [vid_avail], VID_A_VESA ; (OR clears CF: attached)
    jmp short .out
%endmacro
%ifndef KERN_MEGA
; -----------------------------------------------------------------------------
; cp_vx_attach - vx_boot_x's attach, at run time (SPEC.md 120.14)
; in:  BX = vesa_row, just loaded (DRVR_SEG, DRVR_ENT live, nothing called);
;      gfx lock held
; out: CF = 0 attached and VID_A_VESA lit - the display is NOT switched, that
;      is Set Primary's; CF = 1 the card has no VBE or the image refused: the
;      row reads DRVE_HW and is released, as the boot's refusal leaves it.
;      BX preserved
;
; vx_boot_x's steps through this image's hops: ATTACH, arm vx_ep/vx_bpp,
; VXV_INIT with cp_vx_blk, light the bit. The table is the boot's macro
; expanded here (vidext.inc's VX_BLKTAB) and costs the kernel nothing.
; -----------------------------------------------------------------------------
cp_vx_attach:
    call kentm_bp               ; AX..BP - DI the page's pane origin, which
    push es                     ; cp_drv_click reads after the tick (-7, vsp1)
    CP_VX_RM                    ; ATTACH, arm, VXV_INIT, light the bit
.refuse:                        ; BX = vesa_row on every way in (vsp1)
    mov byte [bx+DRVR_ERR], DRVE_HW ; 'No hardware found': no VBE here
    mov word [vx_ep+2], 0
    CPXC drv_release
    stc
.out:
    pop es
    jmp kretm_bp                ; (BX comes back vesa_row, as it went in)
%else
; -----------------------------------------------------------------------------
; cp_vx_attach - kern_mega's arm, in PROTECTED MODE (SPEC.md 120.21)
; in/out: as kern_big's above. The image was loaded LOW (drv_hi skips
;      vesa_row) and is moved above 1MB here once it is armed
;
; ATTACH is the one call that needs real mode - its int 10h hops onto the
; image's own stack and it reads the BIOS's mode list through a real-mode far
; pointer - so it goes down through the reflection of a BIOS service, which
; already keeps the whole machine across the trip (mega_svc: the masks, the
; ROM's ticks, the 286's reset, DS and ES as segments and back): IVT 18h,
; which nothing raises while the system runs, is pointed for one `int 18h` at
; cpm_tr copied into a conventional claim, and the trampoline far-calls the
; image's dispatcher with the segment mega_svc made of its selector. INIT,
; VXV_PM and the hook are protected mode's, as the boot's mega_vxpm does them.
; -----------------------------------------------------------------------------
cp_vx_attach:
    call kentm_bp               ; AX..BP - DI the page's pane origin, which
    push es                     ; cp_drv_click reads after the tick (-7, vsp1)
    cmp byte [mega_on], 0       ; REAL MODE (a No-PM refusal, SPEC.md
    jne .pm                     ; 120.21.6): kern_big's steps, as the boot's
    jmp .rm                     ; vx_boot_x attaches there too
.pm:
    mov ax, [bx+DRVR_SEG]
    call MEGA_SEL_CODE:mega_selbasef ; DX:AX = the image's base, which real
    cmp dx, 0x10                ; mode must reach (mega_s2segc's FFFFh would
    jae .refuse                 ; send the trampoline nowhere)
    mov ax, 1
    push bx
    mov bx, MEM_K_DRV           ; CONVENTIONAL (SPEC.md 50.6.14): int 18h's
    call COLD_SEG:mmf_mem_claim_lo ; real mode runs it. DX = its selector
    pop bx
    jc .refuse
    push dx                     ; ...for its free
    mov es, dx
    xor di, di
    mov si, cpm_tr
    mov cx, cpm_tr_end - cpm_tr
    cld
.tr:
    cs lodsb                    ; the trampoline, READ through CS (a code
    stosb                       ; selector is readable, never writable: no
    loop .tr                    ; DS from CS, KERN-MEGA-PLAN 2.4) into the claim
    xchg ax, dx                 ; AX = the claim
    call MEGA_SEL_CODE:mega_selbasef ; DX:AX = its base, below 1MB
    mov cl, 4
    shr ax, cl
    mov cl, 12
    shl dx, cl
    or ax, dx                   ; AX = its paragraph
    MEGA_SEG0 es
    push word [es:0x18*4]       ; IVT 18h banked...
    push word [es:0x18*4+2]
    mov word [es:0x18*4], 0     ; ...and on the trampoline
    mov [es:0x18*4+2], ax
    mov bp, [bx+DRVR_ENT]
    mov cl, [drv_cfg+CFG_VE]
    mov ax, (VX_ABI_VER << 8) | DRVV_ATTACH
    push ds
    push ds
    pop es                      ; ES = KDATA: KERNEL_SEG down there
    mov ds, [bx+DRVR_SEG]       ; DS = the image: its segment down there
    int 0x18                    ; ATTACH, in real mode: SI = the VXS_* table
    pop ds
    MEGA_SEG0 es                ; (no flag moves from here to the popf)
    pop word [es:0x18*4+2]      ; IVT 18h back...
    pop word [es:0x18*4]
    pop dx
    pushf
    mov bx, MEM_K_DRV           ; ...and the claim, refused or not
    call COLD_SEG:mmf_mem_free  ; (SI kept: the VXS_* table's offset)
    mov bx, vesa_row
    popf
    jc .refuse
    mov es, [bx+DRVR_SEG]
    push word [es:si+VXS_ENT]   ; the hook's offset, for the arm
    mov al, [es:si+VXS_BPP]
    xor ah, ah
    mov [vx_bpp], ax
    mov ax, cs
    call MEGA_SEL_CODE:mega_cs2dsf
    xchg dx, ax                 ; DX:SI = the block, through our data half
    push ds
    pop es                      ; ES = KDATA, which the image banks
    mov bp, [bx+DRVR_ENT]
    mov si, cp_vx_blk
    mov al, VXV_INIT
    CPXC drv_call               ; row 4 filled - its segment A000h
    mov bx, vesa_row
    pop cx                      ; CX = the hook's offset (INIT spends CX)
    jc .refuse
    mov ax, VGA_SEG
    mov bp, mega_useg
    call MEGA_SEL_CODE:mega_bpcall ; AX = window A's selector (mega_vfixall's)
    jc .refuse
    xchg dx, ax
    mov di, dx
    pushf
    cli                         ; the arm and the hook as one (mega_vxpm)
    mov bp, [bx+DRVR_ENT]
    mov al, VXV_PM
    CPXC drv_call               ; DX = the window, ES = KDATA
    mov bx, vesa_row
    jc .pmno
    mov [vid_vxrow], di         ; row 4's segment: the window's selector
    mov [vx_ep], cx
    mov ax, [bx+DRVR_SEG]
    sub ax, 8
    mov [vx_ep+2], ax           ; the pair's CODE half
    popf
    CP_VX_FSX                   ; FSXM_VBE8's fact (120.16), asked as the boot does
    mov es, [bx+DRVR_SEG]       ; ABOVE 1MB, as the boot's (SPEC.md 120.17):
    test byte [es:DRV_H_DSV], 0x80 ; drv_hi_move re-points [vx_ep+2] itself
    jz .lit
    push bx
    mov dx, es
    mov bx, MEM_K_DRV
    CPXC mem_find_own           ; SI = its record
    pop bx
    jc .lit
    CPXC mem_can_move
    jc .lit
    pushf
    cli
    CPXC drv_hi_move            ; (no room: it stays low, and draws the same)
    popf
.lit:
    or byte [vid_avail], VID_A_VESA ; (OR clears CF: attached)
    jmp short .out
.rm:
    CP_VX_RM                    ; real mode: the image stays a segment, low
.pmno:
    popf
.refuse:                        ; BX = vesa_row on every way in: the input,
                                ; the pop round the claim, mega_useg's (it
                                ; banks BX) and the reloads (-3, vsp1)
    mov byte [bx+DRVR_ERR], DRVE_HW ; 'No hardware found': no VBE here
    mov word [vx_ep+2], 0
    CPXC drv_release
    stc
.out:
    pop es
    jmp kretm_bp                ; (BX comes back vesa_row, as it went in)
; cpm_tr - COPIED into a conventional claim and entered by `int 18h` in REAL
; MODE (above): DS = the image's segment, every other register the verb's.
; A far call to DS:PKG_DISP - drv_pkg_disp's frame - and back through the
; int's frame less its FLAGS, so the dispatcher's CF is the answer
cpm_tr:
    ; STKBALANCE-OK: a far frame built by hand (push cs / call), and `retf 2` drops the int's FLAGS so the driver's CF reaches mega_svc
    sti                         ; (a reflected service runs with IF on)
    push cs
    call .c                     ; the dispatcher's retf comes back here
    retf 2
.c:
    push ds
    db 0x68                     ; push PKG_DISP (a 286 at least: kern_mega)
    dw PKG_DISP
    retf
cpm_tr_end:
%endif
cp_vx_blk:
    VX_BLKTAB
%endif

; -----------------------------------------------------------------------------
; cp_drv_line1 - redraw the reason under one driver row
; in:  AL = row index, DI = pane left, BP = pane top; gfx lock held
; out: nothing; DI and BP kept, AX..SI NOT (driver size pass 2): every caller
;      is a page proc, whose bank is cp_item_paint's or cp_item_click's, or
;      cp_tick_x, which banks for itself, and none reads them after; leaves [gfx_color] = CBLACK
;
; The strings differ in length, so the line is erased before it is drawn - the
; cpf_buf_cap idiom - and the erase is where this page's one drawing bug
; lived. The line's first row IS the checkbox's last (CP_DSTDY = CP_GW - 1),
; so a wipe starting at the pane margin runs straight through the box and
; takes its bottom edge off. It starts at CP_PLX, the column the text itself
; starts at, which is both the correct span and a narrower fill: nothing left
; of CP_PLX on this row belongs to the reason line.
;
; cp_drv_paint got away with it because it letters the reasons FIRST and draws
; the boxes last; the click path did the opposite, so every click ended with
; every box on the page missing its bottom line - the clicked row's and, since
; both painters walked all of drv_tab, the untouched row's too.
; -----------------------------------------------------------------------------
cp_drv_line1:
    call cp_drvrow              ; AL survives both of these
    cmp word [bx+DRVR_FILE], 0
    je .out
    call drv_status_x               ; SI = what it is doing right now (NEAR:
                                    ; the body is in this image)
    call cp_drv_rowy                ; DX = this row's glyph top
    add dx, CP_DSTDY
    mov ax, CP_PLX                  ; ...and NOT CP_PMX: see above
    mov cx, CP_DSX1 - 1             ; ...and its tail stops short of the
    call cp_drv_linex               ; SCROLL ARROWS on the right, which share
.out:                               ; the row's scan lines too: a clear to the
    ret                             ; pane's edge wiped a band through the
                                    ; down arrow, and the click path does not
                                    ; redraw the arrows (the longest reason,
                                    ; drv_e2's 22 cells from CP_PLX, ends at
                                    ; 197)

%endif ; OS88_DRIVERS

; -----------------------------------------------------------------------------
; cp_drv_line - one VARIABLE-LENGTH text line of the pane (module internal)
;
; in:  DI = pane left, AX = the line's LEFT inset from the pane, DX = the
;      line's baseline y, SI -> the string or 0 for none; gfx lock held
; out: nothing (all registers preserved; leaves [gfx_color] = CBLACK)
;
; THE RUN GOES FIRST AND THE CLEAR IS ONLY THE TAIL (SPEC.md 31.9.3). This
; used to be cp_drv_wipe - fill the whole line white - and then a cp_run over
; it, which is SPEC.md 13.14.6 rule 1: on a 4.77 MHz 8088 the line is blank
; for the width of a fill before a letter of it comes back.
;
; font_run is OPAQUE, so it lays its own paper under every cell it covers
; (SPEC.md 6.1) and the only thing an erase was ever for is the TAIL of a
; LONGER previous string. So the string is drawn where it goes and then the
; pixels between its end and the pane's right edge are cleared - one write
; each, nothing written twice, and no interval in which the line reads empty.
;
; THE WIDTH COMES FROM font_width AND NOT A LOCAL strlen. It is 8 * length
; today and a local loop would be a dozen bytes cheaper, but a second opinion
; about how wide a string is, is a second opinion that can drift - and
; font_width is FAR-ENTERED already (SPEC.md 2.6.1), so this costs no kernel
; byte at all.
;
; The inset is an argument rather than CP_PMX because a line does not always
; own the pane's full width: a driver row's reason line shares a scan line
; with that row's checkbox and must not erase into it. A caption, which has
; nothing to its left, passes CP_PMX.
; -----------------------------------------------------------------------------
cp_drv_line:
    push cx
    mov cx, CP_PRGT             ; ...to the pane's own last column
    call cp_drv_linex
    pop cx
    ret

; cp_drv_linex - the same, the tail cleared only to pane column CX
cp_drv_linex:
    call kentm_si                ; KENT: push ax..si
    push cx                     ; the clear's last column, pane-relative

    add ax, di                  ; AX = the line's left, in screen x
    mov bx, ax                  ; BX = it, kept clear of the calls below
    or si, si
    jz .clear                   ; no string: the whole line is the tail

    mov cx, bx                  ; ...the string first, opaque, and THE INK
    call cp_brun                ; SET BEFORE THE RUN (cp_brun). cp_run takes
                                ; it from [gfx_color] and the wipe this
                                ; replaced left it CBLACK on its way past -
                                ; so drawing the text first, without this,
                                ; letters the line in whatever pen the last
                                ; caller happened to leave behind. BX and DX
                                ; need no saving across it or font_width:
                                ; font_run keeps every register (clobbers
                                ; flags and the pen), font_width all but AX
    call KERNEL_SEG:font_width  ; AX = 8 * length (it sets its own ES)
    add bx, ax                  ; BX = one past the string's last column
.clear:
    pop cx
    add cx, di                  ; the caller's last column, in screen x
    mov ax, bx
    cmp ax, cx
    ja .out                     ; the string filled the line: nothing to clear
    mov bx, dx
    add dx, 7
    call cp_wfill
.out:
    call cp_black
    jmp kretm_si


; =============================================================================
; THE PAGE STRINGS, IN THE IMAGE (SPEC.md 2.8.6, 31.9)
; =============================================================================
; 443 bytes of page-body text that used to sit in `.text` and be resident for
; the life of the machine so that a panel nobody had opened could draw itself.
; They are here now, in CTRL.DRV's own image, which is claimed when the panel
; opens and given back when it closes.
;
; **The list names moved last** (kernel size pass 8). SPEC.md 31.9's
; `DSV_CPNAME` trap is about the ITEM LIST: a row's name may be a static
; string OR a driver's staged one, and `cp_list` draws it through DS - so a
; pointer into another segment renders that segment. They stayed resident on
; that argument, and it only ever required that a name be STAGED before it is
; drawn, which cp_item_name now does for a static row exactly as the driver's
; slot does for a driver's. The item table came with them, and the heading -
; the same string - is drawn by cp_item_paint rather than by each page.

; The module-cannot-load path reads NONE of these: `cp_open_x` is `.cold` and
; letters `cp_s_noload` / `cp_s_nodrv` out of `cp_opentab`, all of which stay
; in `.text`. A refusal costs no module read and reads no moved string.
;
; **Every reader goes through CPSTAGE/CPSTAGEX and `tools/os88ovlchk.py`
; refuses one that does not** - see the composer below. Do not write a bare
; `mov si, cp_s_*` here; it assembles, it draws rubbish, and the gate is the
; only thing between the two.
; -----------------------------------------------------------------------------
; ANY ROW HERE MAY BE HIDDEN, AND ITS POSITION DOES NOT MATTER (SPEC.md
; 31.10.1). Display is the one that is - a machine with one adapter has
; nothing to choose between - and it USED to have to be last, because
; [cp_sel] and every consumer of it indexed this table by the row's position
; in the DRAWN LIST. Hiding a row in the middle then renumbered every row
; below it, which is a second opinion about what the user clicked on at four
; call sites, so "last" was doing real work and was a real constraint: it had
; been spent here and by drv_tab's settings bitmap (SPEC.md 51.2.1), and
; SPEC.md 41.12 nearly spent it a third time.
;
; The two spaces are separated now. [cp_sel] and every routine below name a
; RECORD (an index into this table, stable for the life of the build);
; cp_list and cp_pick work in VISIBLE ORDINALS, and cp_v2r is the one place
; that converts. So [cp_hide] can carry a bit for any row, and the order here
; is free.
cp_items:
    CPITEM cp_s_sched, cp_sched_paint, cp_sched_click, cp_radios
    CPITEM cp_s_time,  cp_time_paint,  cp_time_click,  cp_time_ctls
%ifdef OS88_DRIVERS             ; SPEC.md 51.0: kern_small can load no driver,
    CPITEM cp_s_drv,   cp_drv_paint,   cp_drv_click,   cp_drv_ctls
%endif                          ; so the page has nothing to list and is not
                                ; offered - and its bodies are not assembled
    CPITEM cp_s_vid,   cp_vid_paint,   cp_vid_click,   cp_vid_ctls
    ; THE ORDER IS THE LIST'S, and it is grouped (SPEC.md 31.14.2): Sound,
    ; Theme and Dock are how the machine looks and sounds, so they stand
    ; together; the appended Keyboard row preserves every existing page ID
    CPITEM cp_s_snd,   cp_snd_paint,   cp_snd_click,   cp_snd_ctls
%ifdef OS88_THEME
    CPITEM cp_s_thm,   cp_thm_paint,   cp_thm_click,   cp_thm_ctls
%endif
%ifdef KERN_BIG                 ; SPEC.md 136.8: no wallpaper on kern_small
    CPITEM cp_s_wal,   cp_wal_paint,   cp_wal_click,   cp_wal_ctls
%endif
%ifdef DOCK_OPT
    CPITEM cp_s_dock,  cp_dock_paint,  cp_dock_click,  cp_dock_ctls ; 31.13
%endif
%ifdef OS88_DRIVERS             ; SPEC.md 31.14: the page is SYSTEM.CFG's, and
    CPITEM cp_s_fdd,   cp_fdd_paint,   cp_fdd_click,   cp_ret ; kern_small
%endif                                                         ; reads none
cp_items_key:
    CPITEM cp_s_key,   cp_key_paint,   cp_key_click,   cp_key_ctls
%ifdef OS88_DRIVERS             ; SPEC.md 31.17: SYSTEM.CFG to a file and back,
    CPITEM cp_s_bak,   cp_bak_paint,   cp_bak_click,   cp_bak_ctls ; which
%endif                          ; kern_small, reading none, has no use for
cp_items_end:
CP_ITEMS  equ (cp_items_end - cp_items) / CP_ISTRIDE
%if CP_IVID >= 8 || CP_ITEMS > 16
%error "ctrl: the hideable Display record must fit cp_hide; later records are always visible"
%endif
%if (cp_items_key - cp_items) / CP_ISTRIDE != CP_IKEY
%error "ctrl: Keyboard must append without renumbering existing page records"
%endif
%ifdef OS88_DRIVERS
%if CP_IFDD != (cp_items_key - cp_items) / CP_ISTRIDE - 1
%error "ctrl: CP_IFDD must name the Floppy record, just before Keyboard"
%endif
%endif
%ifndef DOCK_OPT
%if CP_ITEMS + 3 > (CP_CH - CP_I0Y) / CP_IROWH
%error "ctrl: the item list can overflow its pane - grow CP_CH (SPEC.md 31.1)"
%endif
%endif

; The list names. Each is ALSO its page's heading, which cp_item_paint draws
; before it dispatches (SPEC.md 31.9) - so one string, one reader, and it
; lives in the image beside its only reader. 'Sound' and 'Display' are
; driver.inc's DRV_TITLES strings where this image carries that block (the
; Sound row, the VESA row's tail): the block is in this image beside the
; Drivers page since kernel size pass 14, so one copy serves both readers.
CPS cp_s_sched, 'Scheduler'
CPS cp_s_time,  'Date/Time'
%ifdef OS88_DRIVERS
CPS cp_s_drv,   'Drivers'
CPS cp_s_fdd,   'Floppy'
CPS cp_s_bak,   'Backup'
%endif
%ifdef VID_EXT                  ; 'Display' is the VESA row's title's TAIL,
cp_s_vid    equ drvt_vesa + 5   ; 'VESA Display' (DRV_TITLES, driver.inc - in
%else                           ; this image too): one copy (driver size pass 2)
CPS cp_s_vid,   'Display'
%endif
CPS cp_s_key,   'Keyboard'
%ifdef OS88_DRIVERS             ; ...and 'Sound' IS that block's Sound row,
cp_s_snd    equ drvt_sound      ; in this same image since kernel size pass 14
%else                           ; (driver size pass 2)
CPS cp_s_snd,   'Sound'
%endif
%ifdef OS88_THEME
CPS cp_s_thm,   'Theme'
%endif
%ifdef DOCK_OPT
CPS cp_s_dock,  'Dock'
%endif
cp_s_gone:  db 0                ; the empty string: what a vanished driver's
                                ; list row letters as (cp_item_name's guard)

%ifdef OS88_THEME
CPS cp_s_tbrt,  'Bright'
CPS cp_s_tdrk,  'Dark'
%ifdef KERN_BIG
cp_s_tclr   equ cp_s_vfc + 6    ; ...and the third, VGA's alone (SPEC.md
                                ; 76.12): 'Color', Force Color's tail, below
CPS cp_s_twin,  'Windows'       ; ...and the fourth (SPEC.md 76.14)
TOASTSTR cp_s_tnowin, 'WIN95.DRV not loaded' ; ...and its refusal (76.14.1),
                                ; a TOAST, so TOASTSTR's bound (24) and not
                                ; CPS's (CP_SBUF 28, which it implies)
%endif
%ifdef WM_ANIM
CPS cp_s_tanim, 'Window Animations'
CPS cp_s_ton,   'On'
CPS cp_s_toff,  'Off'
%endif
%ifdef KERN_BIG
CPS cp_s_tsave, 'Screen Saver'  ; the button, SPEC.md 79.7. The settings
                                ; window's own eleven strings are in
                                ; SAVER.DRV, which is a segment of its own and
                                ; is on the disk (SPEC.md 79.2) - this is now
                                ; the only byte the feature costs the panel,
                                ; and it is not resident either
CPS cp_s_tcust, 'Customize...' ; the button beside Color, SPEC.md 76.14 - the
                                ; eight preset names are THMPAL.DRV's own, on
                                ; the disk, for SAVER.DRV's identical reason
%endif
%endif

%ifdef DOCK_OPT
CPS cp_s_kbot,  'Bottom'        ; the Dock page (SPEC.md 31.13)
CPS cp_s_kleft, 'Left'
CPS cp_s_kright, 'Right'
CPS cp_s_kauto, 'Auto-hide'

%endif
CPS cp_s_pre,   'Pre-emptive'
CPS cp_s_coop,  'Cooperative'
CPS cp_s_cap,   'Takes effect immediately'

%ifdef GFX_VGA
CPS cp_s_vvga,  'Vga 640x480'
%endif
CPS cp_s_vherc, 'Hercules 720x348'
CPS cp_s_vcga,  'Cga 640x200'
%ifdef GFX_VGA
CPS cp_s_vega,  'Ega 640x350'
CPS cp_s_vmcga, 'Mcga 640x480'  ; SPEC.md 39.35: the SIXTH row, kind 5
%else
; kern_small has no planar renderer (kernel.asm, GFX_VGA), so vid_detect never
; answers VID_VGA or VID_EGA and vid_probe_avail never sets either bit: those
; two rows cannot be listed and need no name. The slots stay, so the table is
; still indexed by the VID_* enum (CTRL.DRV size pass 1)
cp_s_vvga   equ cp_s_vcga
cp_s_vega   equ cp_s_vcga
%endif
; FOUR ROWS SINCE SPEC.md 39.24, and the table is indexed by the VID_* enum -
; so this row is EGA's because it is fourth, not because of its name. It lives
; here rather than beside cp_s_vid because SPEC.md 51.5.3 moved the page's
; strings into CTRL.DRV's image; adding it up there would put 14 bytes back
; into every machine's resident .text.
%ifdef VID_EXT
cp_vidnam:  dw cp_s_vvga, cp_s_vherc, cp_s_vcga, cp_s_vega, cp_vvesa_buf
            dw cp_s_vmcga       ; kind 5 (SPEC.md 39.35), after VESA's
cp_vvesa_buf: db 'Vesa '         ; ...and the FIFTH is COMPOSED (SPEC.md 120.6):
            times 12 db 0        ; 'Vesa 1024x768x16' at the longest, space-
                                ; padded to that length, written by
                                ; cp_vid_vxlabel through ES before the rows
                                ; are drawn
    VXC_TABLES                  ; vxc_x8tab / vxc_y8tab, the class's four
                                ; widths and heights (vxabi.inc, one source
                                ; with the driver)
%else
cp_vidnam:  dw cp_s_vvga, cp_s_vherc, cp_s_vcga, cp_s_vega
 %ifdef GFX_VGA                 ; NOVIDEXT: VESA's slot is never indexed
            dw 0, cp_s_vmcga    ; (no driver, no bit), MCGA's is
 %endif
%endif
CPS cp_s_vact,  'Set Primary'

; RGBI order for lookup; each record names the next choice. White, green
; and amber are adjacent so the common phosphor colours are one click apart.
cp_inktab:  dw 0, cp_ink_navy, cp_ink_pine, cp_ink_teal, cp_ink_maroon
            dw cp_ink_purple, cp_ink_amber, cp_ink_silver, cp_ink_grey
            dw cp_ink_blue, cp_ink_green, cp_ink_aqua, cp_ink_red
            dw cp_ink_pink, cp_ink_yellow, cp_ink_white
cp_ink_white:   db 10, 'Ink: White', 0
cp_ink_green:   db  6, 'Ink: Green', 0
cp_ink_amber:   db  1, 'Ink: Amber', 0
cp_ink_navy:    db  2, 'Ink: Navy', 0
cp_ink_pine:    db  3, 'Ink: Pine', 0
cp_ink_teal:    db  4, 'Ink: Teal', 0
cp_ink_maroon:  db  5, 'Ink: Maroon', 0
cp_ink_purple:  db  7, 'Ink: Purple', 0
cp_ink_silver:  db  8, 'Ink: Silver', 0
cp_ink_grey:    db  9, 'Ink: Grey', 0
cp_ink_blue:    db 11, 'Ink: Blue', 0
cp_ink_aqua:    db 12, 'Ink: Aqua', 0
cp_ink_red:     db 13, 'Ink: Red', 0
cp_ink_pink:    db 14, 'Ink: Pink', 0
cp_ink_yellow:  db 15, 'Ink: Yellow', 0
%ifdef KERN_BIG
CPS cp_s_vfc,   'Force Color'   ; SPEC.md 31.10.4 - and its last five
                                ; letters are the Theme page's 'Color' row
                                ; (cp_s_tclr), one copy (driver size pass 2)
%endif
; The Display caption, inside the pane's 27-character limit. It is ONE string
; and the page's only constant line: it says what the button does, on every
; state the page can be in. It had three answers once - 'No other adapter
; found' went when SPEC.md 31.10.1 stopped drawing the page at all on a machine
; with one adapter, and 'This adapter is running' - SPEC.md 47 rule 7's
; say-why-not for the greyed button - went at SPEC.md 31.10.3, where the room
; it was holding paid for the desktop line's own label. So nothing here follows
; the selection: cp_vid_click no longer redraws it, and it is drawn once,
; inline in cp_vid_paint, on ground cp_page has already erased.
CPS cp_s_vcap,  'Switches now, and is kept'

%ifdef KERN_BIG
CPS cp_s_p150,  '50 Hz'
CPS cp_s_p160,  '60 Hz (PC1)'
CPS cp_s_vdesk, 'Desktop Extension Mode:'
CPV_DESKN   equ $ - cp_s_vdesk - 1   ; ...measured rather than counted, so the
                                     ; guard below cannot go stale behind an
                                     ; edit to the string above it. Both moved
                                     ; WITH the string: measured from `.text`
                                     ; this would have subtracted two
                                     ; different address spaces, and the guard
                                     ; has to follow what it measures
%if CP_PMX + CPV_DESKN*8 > CP_PRGT
%error "ctrl: the Display page's desktop label runs past the pane (31.10.3)"
%endif
CPS cp_s_vsing, 'Single'
%ifdef DOCK_OPT
cp_s_vrgt   equ cp_s_kright     ; the Dock page's 'Right' (driver size pass 2)
%else
CPS cp_s_vrgt,  'Right'
%endif
CPS cp_s_vblw,  'Below'
cp_vmodnam: dw cp_s_vsing, cp_s_vrgt, cp_s_vblw
%endif

CPS cp_s_sspk,  'PC Speaker'
CPS cp_s_sfm,   'AdLib'
CPS cp_s_ssb,   'Sound Blaster'
CPS cp_s_slpt,  'Covox'
cp_s_slptn:  db 'LPT', '1' - CPS_NROW, 0  ; the port label's stem: its
                                ; digit is staged as this plus CPS_NROW + n
CPS cp_s_stest, 'Test'

; The Date/Time page names the RTC ladder tier that answered (SPEC.md 37.90),
; not just yes/no: on a machine whose clock will not hold a setting, which of
; the four answered is the whole diagnosis, and there is nowhere else to see
; it. **Indexed by [clk_tier], i.e. by the CLK_T_* enum - NOT by the order
; clk_probe tries them in, which is a different order.**
%ifdef OS88_RTC                 ; ...the four rungs' names exist only where
CPS cp_s_thw,   'Hardware clock: '              ; a rung can answer (SPEC.md
CPT_HWN     equ $ - cp_s_thw - 1                ; 37.0.1): kern_small's caption
CPS cp_s_tnrt,  'none'                          ; is cp_s_tnrt, always, and
CPS cp_s_trt1,  'AT 70h'                        ; whole. Here the prefix is
CPS cp_s_trt2,  '58167 2C0h'                    ; drawn once and the rung's
CPS cp_s_trt3,  '5C01 2C0h'                     ; name after it
CPS cp_s_trt4,  'BIOS'
CPS cp_s_trt5,  '58167 2C0/1'                   ; CLK_T_NSX: the latched card
CPS cp_s_trt6,  '5C15 2C0/1'                    ; CLK_T_RPX: its Ricoh twin
%else
CPS cp_s_tnrt,  'Hardware clock: none'
%endif
%ifdef OS88_RTC
cp_rtcnam:  dw cp_s_tnrt, cp_s_trt1, cp_s_trt2, cp_s_trt3, cp_s_trt4
            dw cp_s_trt5, cp_s_trt6
%endif
CPS cp_s_t12,   '12-hour clock'         ; option row 0 label
CPS cp_s_tsec,  'Seconds in menu bar'   ; option row 1 label
CPS cp_s_tplus, '+'
CPS cp_s_tminus, '-'
CPS cp_s_tcol,  ':'

; -----------------------------------------------------------------------------
; cp_stage - copy one of the strings above down into the KERNEL segment
; in:  SI -> a NUL string in THIS IMAGE (CS)
; out: SI = cp_sbuf, holding a copy of it
; clobbers: nothing else (flags)
;
; `clo_cat`'s idea (SPEC.md 2.8.6) and deliberately NOT `clo_cat`'s SHAPE.
; clo_cat concatenates into a caller-supplied DI and leaves DI advanced; in
; this file **DI is the pane's left edge at every one of the call sites**
; (cp_paint dispatches DI = pane left, BP = pane top), so a composer written
; to that shape would destroy the pane origin and draw every page in the wrong
; place - assembling cleanly and passing every gate. AX and DI are banked here
; for exactly that reason, and CX because the copy is BOUNDED.
;
; The bound is the second half of the buffer's guard: CPS refuses a string
; that will not fit at assembly time, and this refuses to write past the end
; of cp_sbuf at run time even for a string CPS never saw. A bypass truncates a
; caption; it does not corrupt the kernel.
;
; `lodsb` is not used and cannot be: it reads DS:SI, and DS is KERNEL_SEG here.
; os88ovlchk.py refuses it in a module image for that reason.
; -----------------------------------------------------------------------------
; THE IMAGE'S OWN SHARED-EPILOGUE LADDER (kernel.asm's, SPEC.md 15.1.2, one
; segment along). `jmp kretm_si` IS `pop si / pop dx / pop cx / pop bx /
; pop ax / ret`. The kernel's ladders are a CS away from here, so the image
; carries its own: 39 routines spend three bytes on the jump instead of four to
; eight on the run and its `ret`. Near only - no far entry (a `retf`) takes
; it. tests/unit/t_asmrules.py reads the rung -> pop map out of THIS ladder as
; well as the kernel's, and stkbalance walks a rung as a continuation; a rung
; nothing jumps to is a build error there, so only used rungs are labelled.
; -----------------------------------------------------------------------------
; ...AND ITS PROLOGUE HALF (kernel.asm's kentc_*, one segment along).
; `call kentm_si` IS `push ax / bx / cx / dx / si`, and `call kentm_bp` the
; same through `push bp`: the words land exactly where the pushes would put
; them, so the routine's own pops and the ladder below end it unchanged.
; Stack only - every write is at or above SP, so an interrupt can land
; anywhere in here - and no flag moves, so a routine that takes an input in
; CF (cp_fdcap) keeps it. 3 bytes a site against 5 and 7.
; -----------------------------------------------------------------------------
section .modc                   ; THE LADDER IS THE CORE'S (SPEC.md 2.8.7):
                                ; cp_flush_x ends on kretm_cx, and the panel
                                ; reaches it near from .modu either way
kentm_si:
    ; STKBALANCE-NET: +5 - banks AX..SI on the CALLER's stack; its epilogue pops them
    push bx
    push cx
    push dx
    push si                     ; [si][dx][cx][bx][ret]
    mov si, sp
    push word [ss:si+8]         ; [ret][si][dx][cx][bx][ret]
    mov [ss:si+8], ax           ; ...[bx][ax]
    mov si, [ss:si]             ; SI back
    ret

kentm_bp:
    ; STKBALANCE-NET: +7 - banks AX..BP on the CALLER's stack; its epilogue pops them
    push bx
    push cx
    push dx
    push si
    push di
    push bp                     ; [bp][di][si][dx][cx][bx][ret]
    mov bp, sp
    push word [bp+12]           ; [ret][bp]...[bx][ret]
    mov [bp+12], ax             ; ...[bx][ax]
    mov bp, [bp]                ; BP back
    ret

; -----------------------------------------------------------------------------
kretm_bp:         pop bp
kretm_di:         pop di
kretm_si:         pop si
kretm_dx:         pop dx
kretm_cx:         pop cx
                  pop bx
                  pop ax
                  ret

%ifdef KERN_BIG
; -----------------------------------------------------------------------------
; cp_stagen - CPSTAGEN's body: entry AL of the image table in the word after
; the call, staged; it returns past the word. out: SI = cp_sbuf; AX
; clobbered. FALLS INTO cp_stage (kern_mega size pass 3)
; -----------------------------------------------------------------------------
cp_stagen:
    pop si                      ; SI -> the table's address
    cbw                         ; (an index is < 128)
    shl ax, 1
    add ax, [cs:si]
    inc si
    inc si
    push si                     ; ...and the real return is past it
    xchg si, ax
    mov si, [cs:si]
%endif
; -----------------------------------------------------------------------------
; cp_stage - an image string at CS:SI into cp_sbuf; out: SI = cp_sbuf. The
; CORE's (kernel size pass 16), so cpc_save's two filenames stage through it
; too: the file API reads a name through DS
; -----------------------------------------------------------------------------
cp_stage:
    push ax
    push cx
    push di
    mov di, cp_sbuf
    mov cx, CP_SBUF - 1         ; ...so the terminator below always fits
    cld
.c:
    cs lodsb                    ; (the image's: `cs`)
    mov [di], al                ; DS = KERNEL_SEG (SPEC.md 2.8), which is where
    inc di                      ; cp_sbuf is
    or al, al
    jz .z
    loop .c
    mov byte [di], 0            ; the bound was hit: terminate what was copied
.z:
    mov si, cp_sbuf
    pop di
    pop cx
    pop ax
    ret
section .modu


section .cold                   ; far entries: the resident thunks in
                                ; kernel.asm reach the bodies above through
                                ; these, which is what lets every body keep
                                ; the near `ret` it always had
;
; **Four of the six now LOAD before they dispatch (SPEC.md 2.8.1).** The
; kernel.asm side is untouched - `cp_paint: call COLD_SEG:cpf_cp_paint` is the
; same five bytes it always was - which is what keeps this mechanism off
; `.text`, the guard nothing can raise. What changed is here, where the body
; used to be one segment away and is now none or one, depending on whether the
; user has opened the panel yet.
;
; The shape is the same two lines each time and it is worth reading once:
;
;   call cpf_need      - "make MOD_CTRL resident", CF = 1 if it could not be.
;                        It banks AX because the caller's AL/AH may be
;                        arguments (cp_tick_x takes none, cp_onclick_x takes
;                        CX/BX, and the next module to use this will take
;                        something else); mod_need preserves every other
;                        register itself, and `pop` does not touch CF, so
;                        mod_need's answer survives the unbanking.
;   jc  .gone
;   call far [mod_fp + K]
;
; K is an assembly-time constant, so the dispatch takes no register and needs
; no scratch word two callers could race for. `.gone` is a refusal and the
; CALLER owes the user an explanation - ui_cp_open puts up the toast for the
; three launch paths, which is the only place a human is waiting on one.
;
; cpf_need - make the Control Panel image resident. Out: CF = 1 it is not.
; A NEAR call, and so is the mod_need inside it: the loader is .cold too, so
; this whole mechanism reaches nothing through .text.
cpf_need:
    push ax
    mov al, MOD_CTRL
    call mod_need
    pop ax
    ret

cpf_shutdown:
    call cp_open_need           ; same refusal as opening the Control Panel
    jc .out
    call far [CPFP + CPE_SHUTDOWN*4]
    push di
%ifdef OS88_DRIVERS
    call cp_unpin               ; cancellation must not pin the image, unless
%else                           ; an open panel still owns it (driver.inc)
    mov al, KIND_CTRL
    KDOOR inst_find_kind
    jnc .kept                  ; an open panel still owns CTRL.DRV
    mov al, MOD_CTRL
    call mod_drop              ; cancellation must not pin the image
.kept:
%endif
    pop di
.out:
    retf

cpf_cp_paint:
    call cpf_need
    jc .p_gone
    call far [CPFP + CPE_PAINT*4]
.p_gone:                        ; the window is up and its content cannot be
    ret                         ; drawn. ui_cp_open makes this unreachable in
                                ; practice by loading BEFORE app_launch; it is
                                ; here because "unreachable" is a claim about
                                ; today's callers

; ...and cp_onkey's shim does NOT call mod_need either: a key reaches the
; panel only while its window is on screen, and the image is loaded before the
; window opens and dropped when it closes - so a mod_need here would only ever
; be a floppy read on a keystroke. If the image is somehow gone the slot rests
; on mod_gone, which keeps every register and returns: the key is dropped,
; which is what an unclaimed key does anyway (SPEC.md 31.9.2).
; THESE ARE NEAR PROCS, every one of the four: cp_tpl and cp_kinit name them
; and wm_pkgcall calls a kernel window's callbacks near in `.cold` (SPEC.md
; 2.6.3).

cpf_cp_onclick:
    call cpf_need
    jc .c_gone
    call far [CPFP + CPE_ONCLICK*4]
.c_gone:
    ret
cpf_cp_onkey:
    call far [CPFP + CPE_ONKEY*4]
    ret

; SPEC.md 13.8.3's two edges. They do NOT call mod_need, and that is the
; difference from every shim above: a release or a drag can only follow a
; PRESS this panel took, and taking it is what loaded the image - so if the
; module is gone the arm is stale and there is nothing to fire. Loading the
; Control Panel off a floppy to answer a mouse movement would be absurd, and
; mod_need on the drag path would do it eighteen times a second.
;
; NOR DO THEY ASK mod_live, which is cpf_cp_onkey's shape and the same answer:
; with no image the slot rests on mod_gone - CF = 1, every register kept -
; which is exactly what `push ax / mov al, MOD_CTRL / call mod_live / pop ax /
; jc` returned on that path (kernel size pass 14, -10 a thunk).
cpf_cp_onup:
    call far [CPFP + CPE_ONUP*4]
    ret
%ifdef KERN_BIG
cpf_cp_ondrag:
    call far [CPFP + CPE_ONDRAG*4]
    ret
%endif

; cp_flush_close is the panel's TEARDOWN (SPEC.md 31.8), so it is also where
; the image is handed back - after the call, because cp_flush_close_x runs
; inside it. Two things make that the right and only place. It is reached on
; BOTH ways the panel stops existing (app_close_win and ui_cmd_reboot), and it
; is gated on [cp_wdirty] here rather than inside, so a machine that never
; opened the panel never loads the module to be told there is nothing to
; write - which is what ui_cmd_reboot would otherwise do on every warm boot.
cpf_cp_flush_close:
    cmp byte [cp_wdirty], 0
    je .f_call                  ; clean close still releases sample glyphs;
                                ; unloaded CPE_FLUSH is the harmless mod_gone
    call cpf_need
    jc .f_drop                  ; the disk went away between opening the panel
                                ; and closing it: [cp_wdirty] stays set, which
                                ; is exactly what cp_flush_close_x's own
                                ; failure path does (SPEC.md 59.6)
.f_call:
    call far [CPFP + CPE_FLUSH*4]
.f_drop:
    push ax
    mov al, MOD_CTRL
    call mod_drop
    pop ax
    retf

; cp_tick is called from ui_task whenever the menu bar's clock TEXT changes -
; once a minute, panel or no panel - and its body is a no-op unless a
; Date/Time page is showing. In the image that no-op costs a floppy read, so
; the resident cp_tick_due_x runs FIRST and is the whole gate: it asks the two
; questions cp_tick_x's own preamble asks ([cp_sel] and a live visible panel)
; out of resident data, and answers CF = 1 only when there is something to
; draw. Without it the machine loaded CTRL.DRV once a minute for ever.
cpf_cp_tick:
    COLDCALL cp_tick_due_x      ; a FAR frame: cp_tick_due_x is the far
                                ; cpf_cp_tick_due (kernel size pass 20)
    jnc .t_gone
    call cpf_need
    jc .t_gone
    call far [CPFP + CPE_TICK*4]
.t_gone:
    retf

; ...and the one that never leaves: cp_tick_due runs once a second forever, so
; it is a resident body - and its own far entry since kernel size pass 20
; (cp_tick_due_x, above). cp_drv_gone was the second of a pair here and its
; far entry had no caller - the body is `.cold` and so is drv_release, its
; only caller, which reaches it near. cp_open_x is its own far entry on every
; kernel: drv_notice_x, the one near caller (OS88_DRIVERS), pushes CS for the
; `retf` (kernel size pass 21, -3: the thunk that was here)

; -----------------------------------------------------------------------------
; cp_open_x - open the Control Panel, or say why not (SPEC.md 2.8.4)
; in:  nothing ([cp_sel] set by the caller if it wants a particular page)
; out: CF = 0 the panel is up; CF = 1 it is not, and the user has been told
; clobbers: flags
;
; **The load happens HERE, before app_launch, and that is the whole of the
; failure design.** Left to cpf_cp_paint, a machine with the wrong disk in the
; drive would open an empty window - a Control Panel with no Control Panel in
; it - and the user would have nothing to act on. Loading first means the
; window is never created, and the refusal is a sentence in the menu bar that
; names the disk (SPEC.md 59): subject, outcome, cause.
;
; It is the only place a human is ever waiting on mod_need, because the panel
; stays loaded from here until cp_flush_close - so every other cp thunk finds
; the image already there and its mod_need is six compares.
; -----------------------------------------------------------------------------
cpf_cp_open:                    ; (FAR: the slot's, and drv_notice_x's through
cp_open_x:                      ; COLDCALL - kernel size passes 20 and 21)
    push ax                     ; the bank is the BODY's, not the load's:
    call cp_open_need           ; cpf_need banks AX itself, but `mov al,
%ifdef KERN_BIG                 ; KIND_CTRL` below and `mov al, 1` at .no do not
    jc .out                     ; cp_open_need's CF = 1 is the answer as it is
    mov ah, CPG_OPEN            ; THE IMAGE OPENS IT (SPEC.md 135.2): the face
    call far [CPFP + CPE_GATE*4] ; chosen, cp_tpl's size, KD_INIT's work, and
                                ; then the app_launch and its beep below, as
                                ; cpg_open - its CF the answer, straight into
                                ; the epilogue (kernel size pass 21, -3: the
                                ; `jmp short .out` and the `stc` it skipped)
%else
    jc .failed
    mov al, KIND_CTRL
    KDOOR app_launch
    jnc .out                    ; the panel itself refused - no instance slot,
                                ; no window. app_launch's own answer, and it
                                ; is not about the disk, so it keeps the beep
                                ; the three call sites used to give it
    KDOOR snd_beep              ; audible refusal (SPEC.md 34.3), which is
                                ; what every one of these call sites did with
                                ; a CF=1 from app_launch before cp_open owned
                                ; the decision
.failed:
    stc
%endif
.out:
    pop ax                      ; (POP keeps CF: one epilogue for all three)
    retf

cp_open_need:
    call cpf_need
    jnc .out
%ifdef KERN_BIG
    call hbf_nodisk             ; ...but THIS one is about the disk, and a
                                ; beep cannot say which disk - and it is the
                                ; SAME sentence Hibernate's refusal says, out
                                ; of one table AND one body (hiber.inc). It
                                ; banks AX, BX and CX itself
%else                           ; kern_small has no hiber.inc arm, so there it
    push ax                     ; keeps the copy below - where it is the only
    push bx                     ; one there is
    push cx
    mov al, 1
    mov bx, cp_opentab
    mov cx, CP_NOPEN
    call ct_toast_say
    pop cx
    pop bx
    pop ax
%endif
    stc
.out:
    ret

section .text
%ifdef KERN_MEGA                ; kernel.asm's [CSEG x] again (the head's
 %xdefine CSEG CTL_CSEGK        ; override)
%endif
