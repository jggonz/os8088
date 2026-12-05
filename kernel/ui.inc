; =============================================================================
; os8088 - ui.inc
;
; The UI task (SPEC.md 13): task 0's forever-loop. Each pass polls the BIOS
; keyboard, drains the system event ring (up to EVQ_CAP records a pass,
; SPEC.md 10.2), runs any deferred instance launch, any pending package load,
; any deferred kernel menu command and any posted full repaint (all outside
; the gfx lock - app_launch, loader_run and ui_cmd manage their own locking),
; and yields.
;
; That deferral channel is what lets a handler running UNDER the gfx lock
; ask for work that needs the lock: inst_launch_post for launches, a
; [ui_pcmd] store and a [ui_post] bump for the kernel's own CMD_*
; (SPEC.md 13). The lock is a non-recursive spin only this task releases, so
; the alternative is a hang. Step 4 is the system clock (SPEC.md 37):
; clk_tick on every pass that sees [ticks] move (SPEC.md 13.12) - it is cheap
; and keeps time whether or not anything is drawn - and, on the second, one
; gfx_lock around the menu bar's clock cell plus any open Date/Time page.
; Mouse-downs in the menu bar run menu_track and route the returned
; (cell, item) pair three ways (SPEC.md 12/13): the System menu and
; Locator's own menus become a CMD_*, dispatched by ui_cmd with no lock
; held so app commands can call app_launch directly (SPEC.md 29); an
; application's own menu (SPEC.md 12.2) is a window callback reached
; through the bar, so its handler runs under the gfx lock and is billed to
; the owning instance exactly like W_ONCLICK.
; A RIGHT mouse-down takes none of that ladder: ui_rdown swallows the bar
; and the desktop, raises a background window without opening anything, and
; hands the press whole to a front window that installed W_ONRC (SPEC.md
; 13.11), and otherwise pops a context menu (SPEC.md 12.4) on the frontmost
; file-manager window's content, a DOCK TILE, whose one item is Close
; (SPEC.md 30.2), and with OS88_SHORTCUTS a desktop shortcut (SPEC.md
; 26.8.5). It never stamps [ui_click_t], which is what keeps a
; right-click from composing with the next left click into a double-click.
; Mouse-downs on windows also hand the clicked window the menu bar
; (SPEC.md 12 - the raise paths repaint anyway, but a click on the window
; that is already frontmost never reaches wm_front), raise or drag them, and
; ARM the chrome boxes, whose matching release QUITs (close box ->
; app_close_win: window, task and state freed; SPEC.md 13.5);
; content clicks on the front window feed its W_ONCLICK under the lock.
; Every wm_* call that repaints is made under the gfx lock, and the drag
; loop's binding rule is honored: the lock is only ever released while the
; XOR outline is erased, and the release path never re-takes the lock it
; already holds (it is non-reentrant, SPEC 7).
; =============================================================================

; What a posted restart ASKED FOR (SPEC.md 20.10). Two values rather than a
; bare flag, because the two doors labelled Restart know different things: the
; System menu's is the user quitting the GUI with the Control Panel possibly
; open and unsaved, and a driver's dialog may have just told them to take the
; floppy OUT - in which case the flush is a mount of an empty drive, seconds of
; frozen UI, and a toast about a disk the user was asked to remove.
UI_RBQ_FLUSH   equ 1            ; flush the Control Panel on the way out
UI_RBQ_NOFLUSH equ 2            ; ...and do not go near a disk at all
UI_RBQ_HIBER   equ 3            ; SPEC.md 87: write the image and stop
UI_RBQ_RESUME  equ 4            ; ...put an image back
UI_RBQ_DOSRUN  equ 6            ; SPEC.md 96.40: hand the machine to kern_dos.
                                ; It needs no arm of its own in ui_task - the
                                ; `cmp al, UI_RBQ_HIBER / jb` below already
                                ; routes everything above it to hbf_perform,
                                ; which is where the module is
UI_RBQ_ASK     equ 5            ; ...and ask whether to, at boot. All three
                                ; are spent by the same top-of-pass site as
                                ; a restart, for the same reason (20.10):
                                ; what they do detaches drivers and yields

UI_TDBLT    equ 9               ; title-bar double-click window, ticks - the
                                ; same half second as DESK_DBLT, FM_DBLCLK
                                ; and FD_DBLCLK, and deliberately the same
                                ; number rather than a shared constant: they
                                ; are four independent detectors and one of
                                ; them may one day want to differ

; -----------------------------------------------------------------------------
; ui_task - the UI task main loop (task 0 jumps here from kmain; never returns)
; in:  nothing
; out: never returns
; clobbers: everything (it is a task entry, not a callable routine)
; -----------------------------------------------------------------------------
; The window painter precedes this entry. Keep its measured instruction
; parity on the 16-bit bus (tests/unit/t_hotpar.py). No code falls through.
%ifdef KERN_BIG
    times (($-$$) & 1) nop
%else
    times ((($-$$) + 1) & 1) nop
%endif
ui_task:
.loop:
%ifdef KFZTRACE
    inc word [khb_uipass]       ; ONE PASS OF THE UI TASK. The watchdog keyed
                                ; on a HELD mutex and never fired in the field,
                                ; which is itself the finding: the lock is
                                ; taken and released over and over, so the
                                ; machine is LIVELOCKED rather than halted and
                                ; no lock-held counter can see it. What does
                                ; not happen is this line.
%endif
    ; --- 0. a posted restart, spent with NOTHING held (SPEC.md 20.10) --------
    xor al, al                  ; READ AND CLEAR IN ONE (kernel size pass 10,
    xchg al, [ui_rebootq]       ; -5): what the poster ASKED for, carried into
    or al, al                   ; AL, and cleared first - ui_cmd_reboot does
    jz .keys                    ; not return, but a path that ever did must
                                ; not find the post still standing. 10 bytes
                                ; where 15 were, which on the 8088's 4-cycle
                                ; byte fetch is about the xchg's own cost
%ifdef KERN_BIG
    cmp al, UI_RBQ_NOFLUSH      ; A KEPT HOLD IS COMMITTED BEFORE THE MACHINE
    je .nokept                  ; GOES (SPEC.md 18.4.9.3): a restart would lose
    call COLD_SEG:dwsf_commit   ; it, and a hibernate zeroes the FAT bank it
.nokept:                        ; may be in. NOFLUSH goes near no disk at all

    cmp al, UI_RBQ_HIBER        ; a hibernate, a resume or the question
    jb .restart                 ; (SPEC.md 87): these DO return - on a
    call COLD_SEG:hbf_perform   ; refusal, a Discard, or once the question
    jmp .keys                   ; is on the screen
.restart:
%endif
    sub al, UI_RBQ_FLUSH        ; 0 = flush the panel first, non-0 = do not
    call ui_cmd_reboot
.keys:
%ifdef KERN_MEGA
    test byte [mega_tellq], 0x7F    ; an NMI, a reset path: say so here,
    jz .nonmi                   ; where a toast may be staged (mega.inc)
    call MEGA_SEL_CODE:mega_tellf
.nonmi:
%endif
%ifdef OS88_COMPACT
    ; --- 0a. …and a posted COMPACTION, for the same reason (SPEC.md 66.4.3) --
    ; A package may not compact its own region from inside its own callback -
    ; a frame is standing in it, which is exactly what mem_in_nest reports - so
    ; OSAPI_MEM_COMPACT's post records the wish and this is where it is spent.
    ; HERE and not in wm_pkgcall's return path: mem_compact's park request
    ; drops [sch_lock] for up to INST_PARKW ticks, which from inside a repaint
    ; holding the gfx lock is a deadlock against OSAPI_MEM_PARKSAFE and not a
    ; slow path. At the top of this loop nothing is held and [wm_pkgd] is 0,
    ; so mem_frameless answers "movable" for the asker's region with no
    ; predicate changed - the feature is WHERE this runs, not new code to let
    ; it run. Not through [ui_rebootq]: hbf_perform LOADS the hibernate module
    ; before it dispatches, and a compaction is not worth a disk read.
    ; kern_small's door refuses every post (SPEC.md 66.0), so there is nothing
    ; to test for there.
    cmp word [mem_cpq], 0
    je .keys2
    call COLD_SEG:mem_cpq_run_x ; spends AX and BX, both dead here
.keys2:
%endif
    ; --- 1. keyboard: poll, and feed the front window's key handler ----------
    mov ah, 0x01                ; any key pending?
    int 0x16
    jnz .typed
    ; --- ...and the one combination no BIOS here enqueues (SPEC.md 9.7.1) ----
    ; Alt+Enter. A period XT ROM has no entry for it at all - measured, the
    ; buffer tail does not move - so int 16h above can never report it and the
    ; scancode is what carries it, exactly as 9.6.4's keypad 5 is carried.
    ; kbd_track latched it; this is the spend, and it goes down the SAME
    ; dispatch a typed key does, so it reaches the front window and nothing
    ; else. Four instructions on a pass with no key, which is most of them.
.altenter:                      ; ...AND THE DELIVERING-BIOS ARM BELOW REJOINS
    xor ax, ax                  ; HERE, which is what makes one latch answer
    xchg ah, [kbd_ae]           ; both. READ-AND-CLEAR IN ONE - kbm_p5spend's
                                ; own idiom, a byte along, and race-free where
                                ; a test and a separate store are not - and the
                                ; latch holds the SCANCODE, so AX is now exactly
                                ; the 0x1C00 an ENHANCED ROM would have given
                                ; us, SPENT whatever happens below
    or ah, ah                   ; ...or 0, which is the ordinary pass with
%ifdef KERN_BIG
    jnz .kwake                  ; nothing latched and is most of them
    ; --- ...and THE WHEEL (SPEC.md 10.4), the same way: a level the mouse
    ; backends add to, read and cleared in ONE instruction (AX is 0, so the
    ; xchg leaves 0 behind), and handed to the window a key would reach - with
    ; the same lock, the same billing and the same target, through W_ONWH
    ; instead of W_ONKEY. However many notches came since the last pass, the
    ; window gets ONE call: a flick on an 8088 is one scroll, not a queue of
    ; them. No blk_wake: the packet that carried the notch already counted,
    ; and blk_pass below spends it. But a notch out of a DARK screen is the
    ; input that wakes it, and SPEC.md 64.2 drops that: left in the level, it
    ; is cleared by blk_pass's wake. AL is 0, so the compare is even (PARITY)
    cmp [blk_on], al
    jne .events
    xchg ax, [mou_whl]
    or ax, ax
    jz .events
    mov bp, WC_ONWHEEL
    jmp short .kdisp
%else
    jz .events                  ; nothing latched and is most of them
    jmp short .kwake            ; the ONE thing this arm still needs is the
%endif                          ; wake, and .typed's is just below
.typed:
    KFZ 1                       ; 1: a key is pending
    mov ah, 0x00                ; fetch it: AL = ascii, AH = scan. AHEAD OF
    int 0x16                    ; blk_wake NOW, which is what lets the latch's
                                ; arm above share the call - and it DELETES the
                                ; pushf/popf that used to carry blk_wake's
                                ; verdict across this int 16h, because there is
                                ; no longer a verdict to carry
    KFZ 2                       ; 2: the key is out of the BIOS buffer
.kwake:
    call blk_wake               ; a key is USER INPUT whatever it turns out to
                                ; be, so the idle clock restarts here (SPEC.md
                                ; 64.2) and CF says whether this keystroke is
                                ; the one that lit the screen. It banks AX
                                ; (blank.inc), so the keystroke survives it
    KFZ 3                       ; 3: blk_wake returned (SPEC.md 64)
    jc .events                  ; the screen was dark, so the user never saw
                                ; the window this would have gone to: drop it
    cmp ah, [kbd_ae]            ; A BIOS THAT DOES DELIVER ALT+ENTER (SPEC.md
    jne .notae                  ; 9.7.1) - SeaBIOS says 1CF0, an enhanced ROM
    or ah, ah                   ; 1C00 - has just handed us the key the ISR
    jnz .altenter               ; ALSO latched, and the SCANCODE IT LATCHED IS
                                ; THE TEST: the two agree only when this typed
                                ; key is that press. So the typed copy is
                                ; dropped and the latch is spent in its place -
                                ; one press, one dispatch, and the AX a package
                                ; sees is 0x1C00 on every BIOS without the
                                ; kernel knowing which spelling this ROM chose.
                                ; The or is the one case the compare cannot
                                ; judge: a BIOS reports an Alt+numpad character
                                ; with AH = 0, which equals an empty latch
.notae:
    call far [KBFP + KBM_E_KEY] ; with no mouse on the machine, the arrows ARE
.kbmk:                          ; the mouse (SPEC.md 9.6) and this key is not
    jnc .events                 ; the application's: CF = 0, the pointer half
                                ; took it. Its SLOT is the gate (9.6.7): on a
                                ; machine that has a mouse, or once the half is
                                ; dropped, it is mod_gone's CF = 1 - a far call
                                ; per keystroke, and the key passes. (`.kbmk`
                                ; is tests/kbmadopt.py's red arm.) 0x1C is not in
                                ; kbm_tab and AL = 0 is not Space, so the
                                ; synthesised key passes through untouched
    KFZ 4                       ; 4: kbm_key passed it through (SPEC.md 9.6)
%ifdef OS88_SHORTCUTS
    call COLD_SEG:desk_key_x    ; Enter / Delete on the DESKTOP's selection,
    jc .events                  ; while Locator owns the bar (SPEC.md 26.8.5).
%endif                          ; With the lock FREE: an open locks itself
%ifdef KERN_BIG
    mov bp, WC_ONKEY            ; WHICH class slot: the wheel joins below
.kdisp:                         ; with WC_ONWHEEL (SPEC.md 10.4), and nothing
%endif                          ; from here to the read spends BP (kernel
                                ; size pass 19: DI's `mov bp, di` went, -2)
    call gfx_lock               ; handler draws; it runs under the lock
    KFZ 5                       ; 5: WE HAVE THE GFX LOCK. A bar that stops at
                                ;    4 is a mutex nobody released
    call wm_top                 ; BX = frontmost visible window, 0 if none
    call COLD_SEG:fdlg_top_x    ; ...unless a modal file dialog is up, which
                                ; takes every key (SPEC.md 38.2)
    KFZ 6                       ; 6: the target window is resolved
    or bx, bx
    jz .key_done
    mov si, bx                  ; W_ONKEY contract: AL=ascii, AH=scan, SI=win
%ifndef KERN_BIG                ; (kern_big's BP is WC_ONKEY or WC_ONWHEEL,
    mov bp, WC_ONKEY            ; loaded above)
%endif
    call wm_hnd                 ; out of the window's class (SPEC.md 11.104):
    jz .key_done                ; ZF = the window may not take keys
    KFZ 7                       ; 7: about to far-call the package. HERE and
                                ; not inside ui_bill: the ladder exists to
                                ; locate a freeze that reaches no package, and
                                ; folded into the shared body these two would
                                ; fire on every click and every menu command
    call ui_bill
    KFZ 8                       ; 8: the handler returned
.key_done:
    call gfx_unlock
    KFZ 9                       ; 9: a healthy keystroke, start to finish

    ; --- 2. events: DRAIN the ring, acting on each record (SPEC.md 10.2) ------
.events:
    VMM_POLL                    ; the VMware absolute pointer (SPEC.md 9.11.3):
                                ; drain its queue into mouse_x/y and the event
                                ; ring BEFORE evq_pop below, so a click it
                                ; carries lands this pass. One byte compare off
                                ; a browser
    call blk_pass               ; spend the mouse ISR's activity flag, and dark
                                ; every monitor once the idle period is up
                                ; (SPEC.md 64.1). AHEAD of evq_pop and not
                                ; down in .tail: the press that woke the
                                ; screen is still in the ring here, and this
                                ; is what drains it rather than letting it be
                                ; dispatched at a window nobody could see
                                ; wm_wake_redo (wm.inc's banner), written HERE:
    cmp byte [wm_wkdef], 0
    je  .wr_done                ; the whole cost on every other pass
    mov byte [wm_wkdef], 0
    mov bx, wm_wins
    mov cx, MAX_WIN
.wr_l:
    pushf                       ; the test and the clear are ONE decision, and
    cli                         ; wm_wake runs on WORKERS (OSAPI_WM_WAKE): a
    cmp byte [bx+W_WKQ], WKQ_EATEN ; switch between them lets one post a
    je  .wr_redo                   ; record and set WKQ_RING for this slot, and
    popf                        ; the clear would then drop that record's flag
    jmp short .wr_n                ; on the floor and post a SECOND for it
.wr_redo:
    mov byte [bx+W_WKQ], WKQ_NONE  ; ...so wm_wake below really posts
    popf                            ; released BEFORE the call below, which
                                    ; takes its own guard
    call wm_wake
    jnc .wr_n
    mov byte [bx+W_WKQ], WKQ_EATEN ; the ring was full: still owed, and the
    mov byte [wm_wkdef], 1          ; next pass tries again
.wr_n:
    add bx, WIN_SIZE
    loop .wr_l
.wr_done:                       ; anything a drag, a resize, a full-screen app
                                ; or a sound bracket ate goes back in the ring
                                ; HERE (SPEC.md 74.1.1) - one byte compare on
                                ; every pass that ate nothing, which is all of
                                ; them. Before evq_pop, so a wake put back this
                                ; pass is dispatched by this pass - and ONCE
                                ; per pass, so it belongs above .evloop rather
                                ; than inside SPEC.md 10.2's drain
    mov byte [ui_drain], EVQ_CAP + 1 ; SPEC.md 10.2: this pass will empty
                                ; the ring, not sip one record from it -
                                ; bounded at the ring's own size, because the
                                ; mouse ISR can push while we dispatch and an
                                ; unbounded drain would starve .tail's ladder
    jmp .yield                  ; ...and the FIRST look goes through .yield's
                                ; byte compare too, not through evq_pop: the
                                ; queue is empty on nearly every pass, and an
                                ; evq_pop that finds it so is ~200 cycles of
                                ; pushes and pops where the compare is ~30
                                ; (kernel hot-paths pass 1, sched-2). The +1
                                ; above is the dec .yield takes on the way
                                ; in, so the drain still allows EVQ_CAP pops.
                                ; A BYTE store and a byte `dec` (the count is
                                ; at most EVQ_CAP + 1, and the word's high
                                ; byte is never read): the near jump's extra
                                ; byte is paid by the store's immediate

.mup:
    ; The release. Two species, and they differ in exactly one way:
    ;
    ;   region 2/3 - the CHROME (SPEC.md 13.5). Fires only if wm_hit at THIS
    ;                point still answers the same window AND the same region.
    ;   region 0   - a PACKAGE's content release (SPEC.md 13.7). Delivered
    ;                WHEREVER it landed, this window's own, because a package
    ;                that is never told cannot un-draw a pressed state or
    ;                decline to act. The kernel guarantees delivery; the
    ;                package decides identity, having no widget layer to ask.
    ;
    ; The arm is spent either way.
    cmp word [ui_armw], 0
    je .yj2                     ; nothing armed: one compare, and the release
                                ; is ignored exactly as it always was. CX/DX
                                ; are the release point, loaded at .evloop.
                                ; NO [ui_click_t] STORE HERE, and that is
                                ; binding: SPEC.md 22/26/38's four detectors
                                ; compare PRESS birth ticks and the
                                ; double-click stays on the down edge
                                ; (SPEC.md 13.6). Stamping here would make
                                ; double-click spacing release-to-release,
                                ; silently - os88mouse.py's dblclick measures
                                ; press-to-press and would keep passing
%ifdef KERN_BIG
    call ui_lit_off             ; the box comes back UP first and always
                                ; (SPEC.md 13.8.1), before the arm is spent and
                                ; before anything acts: app_close_win below is
                                ; about to destroy the window the box is on,
                                ; and every other path here jumps to .yield
                                ; without passing this point again
%endif
    mov si, [ui_armw]
    mov ah, [ui_armr]
    and word [ui_armw], 0       ; spent: every path below leaves it clear
                                ; (`and`, a byte under `mov`: the `or` below
                                ; writes the flags first - kernel size pass 21)
    or ah, ah
    jz .mup_lk                  ; region 0: no identity test at all
    call wm_hit                 ; BX = window under the release, AL = region;
                                ; AH survives it by wm_hit's own contract
    cmp bx, si
    jne .yj2                    ; a different window - two windows' boxes can
                                ; share a point, so this half is not optional
    cmp al, ah
    jne .yj2                    ; ...or the other box on the same title bar
.mup_lk:                        ; ONE lock and ONE liveness test for all three
    call gfx_lock               ; species (kernel size pass 10, -5): the
    test byte [si + W_FLAGS], 2 ; window can have gone between the two
    jz .mup_done                ; passes - a package worker reaching
                                ; inst_task_die, or a command off its own bar.
                                ; For the chrome wm_hit has answered already,
                                ; so this is the belt to that braces; it costs
                                ; a test, and what it guards is a dispatch
                                ; through a freed record (the ui_dispatch
                                ; guard, verbatim)
    or ah, ah                   ; AH is the region still: gfx_lock preserves
    jz .mup_pkg                 ; every register
    mov bx, si
%ifdef KERN_BIG
    cmp ah, 3                   ; THE THREE CHROME REGIONS IN ONE COMPARE
    je .mup_min                 ; (kernel size pass 12): 3 minimize, below it
    jb .mup_close               ; 2 close, and above it 5 - Windows' MAXIMIZE
    call wm_front               ; button (SPEC.md 76.14.4), the double-click's
    call wm_zoom                ; zoom as a button. Only WIN95.DRV's wm_hit
    jmp short .mup_done         ; answers 5, and only on a WF_SIZABLE window -
                                ; and it RAISES, as Windows does: a window
                                ; grown to the desktop under the others would
                                ; show nothing of itself. No armed region is
                                ; 1 or 4 (.chrome arms 2, 3 and 5 alone)
.mup_close:
%else
    cmp ah, 2
    jne .mup_min
%endif
    call app_close_win          ; in: BX; quits the owning instance (or
    jmp short .mup_done         ; hides an ownerless window) - SPEC.md 29
.mup_min:
    call inst_minimize          ; in: BX; flags the instance minimized and
    jmp short .mup_done         ; hides - its dock tile inverts (SPEC.md 30)

.mup_pkg:                       ; SPEC.md 13.7 - the package's release
    mov bp, WC_ONMOUSEUP
    call wm_hnd
    jz .mup_done                ; the package never asked for releases, which
    call ui_bill                ; is every shipped package today
.mup_done:                      ; ONE unlock for all three species
    call gfx_unlock
.yj2:                           ; A TRAMPOLINE: every handler ABOVE .evloop's
    jmp .yield                  ; dispatch and every one in short reach below
                                ; it lands here, one hop from .yield

.evloop:
    mov di, ui_ev
    call evq_pop
    jc .yj2                     ; queue empty. A wake whose record a drain ate
                                ; needs nothing here: it is WKQ_EATEN, and
                                ; wm_wake_redo at the top of the pass already
                                ; put it back in the ring (SPEC.md 74.1.1)
    mov cx, [ui_ev + EV_A]      ; THE POINT, loaded once for every species -
    mov dx, [ui_ev + EV_B]      ; a press's, a release's, the right button's,
                                ; and a wake's window in CX. It was three
                                ; copies of these two loads, one per handler
                                ; (kernel size pass 10, -18)
    mov ax, [ui_ev + EV_TYPE]   ; EVT_MDOWN..EVT_WAKE are 1..4, so the
    dec ax                      ; dispatch is a `dec` a type: a byte where
    jz .mdown                   ; `cmp ax, imm` is three, and every handler
    dec ax                      ; in SHORT reach - the mouse-up above, the
    jz .mup                     ; wake and the right button just below - so
    dec ax                      ; no `je` is the inverted five-byte pair three
    jz .rdown                   ; of them were (kernel size pass 9). The
    dec ax                      ; press is first: it was fourth, behind three
    jnz .yj2                    ; not-taken pairs at 16 cycles each
%if EVT_MDOWN != 1 || EVT_MUP != 2 || EVT_RDOWN != 3 || EVT_WAKE != 4
  %error "ui_task's event dispatch decrements AX once a type: EVT_MDOWN..EVT_WAKE must be 1..4 in that order"
%endif
                                ; ...the right button goes its own, much
                                ; narrower way (SPEC.md 12.4/13); a release
                                ; SPENDS an armed chrome press (SPEC.md
                                ; 13.5); a package's own kick (SPEC.md 74.1)
                                ; runs its wake handler WITHOUT the gfx lock;
                                ; anything else is ignored
.wake:
    mov si, cx                  ; the window that asked; NO lock is taken -
%ifdef KERN_BIG
    inc byte [dws_inwk]         ; (a WSEQF_KEEP hold outlives a wake and
%endif                          ; nothing else, SPEC.md 18.4.9.3; .bss is 0
                                ; at boot, and a nested wake reads 2, which
                                ; commits - the safe way to be wrong)
    call wm_wake_disp           ; the handler takes it itself for a stated
                                ; burst, and may call the file slots (74.1)
%ifdef KERN_BIG
    cmp byte [dws_hold], 0      ; ...so a HELD stream it made ends with it
    je .wkout                   ; (SPEC.md 18.4.9): the lock taken and given
    call gfx_lock               ; back, and the unlock's commit runs where
    call gfx_unlock             ; every other callback's does - a KEPT one
.wkout:                         ; excepted, which is why the byte clears
    dec byte [dws_inwk]         ; only after it
%endif
    jmp short .yj2

.rdown:                         ; the right button is swallowed by a modal
                                ; dialog too (SPEC.md 38.2) - there is no
    call COLD_SEG:fdlg_grab_x   ; context menu it could usefully open
    jc .yj2
    call ui_rdown               ; in: CX/DX, which fdlg_grab preserves (the
    jmp short .yj2              ; left button's path below rests on that too)

.mdown:                         ; CX = click x, DX = click y
    mov ax, [ui_ev + EV_C]      ; publish the click's birth tick for the
    mov [ui_click_t], ax        ; double-click detectors (SPEC 22, 26)

    call COLD_SEG:fdlg_grab_x   ; a modal file dialog swallows every press
    jc .yj1                     ; outside its own frame (SPEC.md 38.2).
                                ; AHEAD of every branch below - modality is
                                ; not a window property, and a press on the
                                ; menu bar must die as firmly as one on
                                ; another window

    call wm_fs_vis              ; a fullscreen window (SPEC.md 11.2) sits
    jc .on_desktop              ; over the bar: route rows 0..19 to wm_hit
                                ; like any other point. The PREDICATE and not
                                ; the latch (SPEC.md 39.17.1): one covering
                                ; the second monitor covers no bar, and
                                ; testing [wm_fs] would make a bar that is
                                ; plainly on screen unclickable
    cmp dx, MBAR_H              ; in the menu bar?
    jae .on_desktop
%ifdef KERN_BIG
    cmp cx, [vid_pw]            ; ...on the display that HAS one (39.16.2).
    jae .on_desktop             ; Display 0 is at the virtual origin, so this
                                ; one compare is the whole test - and without
                                ; it a window in the second monitor's top rows
                                ; cannot be grabbed at all, because every
                                ; press there is swallowed by a menu bar that
                                ; is on another screen
%endif
    cmp cx, [vid_clk_hx]        ; the clock cell at the right end (SPEC 12.1)?
    jae .clock_cell             ; tested BEFORE menu_track: it is not a title
    call ui_loc_gate            ; ...and Locator's own items go grey or live.
                                ; **CX IS THE PRESS'S X ACROSS BOTH GATES AND
                                ; menu_track WANTS IT** - neither saves it, so
                                ; both must honour "all registers preserved"
                                ; all the way down. hb_ok did not (SPEC.md
                                ; 87.2: OSAPI_XM_CAPS answers in DX:CX too),
                                ; and only on a machine with a fixed volume -
                                ; so on a hard-disk boot every bar press
                                ; hit-tested at x = 0 and dropped the System
                                ; menu, and no floppy machine could see it
%ifndef KERN_SMALL
    call COLD_SEG:fm_bar_gate_x ; ...as does a Disk window's Format (22.12),
                                ; whose owner is a WINDOW rather than the
                                ; desktop but whose timing problem is the
                                ; identical one. kern_big only - kern_small
                                ; has no Format item to point anywhere
%endif
    mov bp, menu_track          ; before it can draw them (SPEC.md 47 rule 5)
    call ui_lcall               ; live mouse x; out: AX = CMD_* or 0
    call ui_dispatch
    jmp .yj1

.clock_cell:                    ; speaker first, then the Date/Time cell
    call ui_clkcell             ; OUT OF LINE (kernel size pass 14 on
    jmp .yj1                    ; kern_big): its 43 bytes here put
                                ; fdlg_grab_x's `jc .yj1` above out of a
                                ; byte's reach, and a far conditional is five
                                ; bytes on an 8086. On EVERY kernel since
                                ; kernel size pass 21: its tail is ui_cmd's
                                ; CMD_CTRL too, so kern_small's inline copy
                                ; and ui_cmd's `.ctrl` went (-2 there)

.on_desktop:
%ifdef DOCK_OPT
    cmp byte [dock_up], 0       ; an OPEN hidden dock is over every window
    je .wmhit                   ; (SPEC.md 30.6.1), so it answers first
    call dock_click
    jc .yj1
.wmhit:
%endif
    call wm_hit                 ; BX = window hit (0 = none), AL = region
    or bx, bx
    jz .desk_icons              ; no window: dock, then desktop icons

    call ui_activate            ; clicking a window hands it the menu bar
                                ; (SPEC.md 12), and the bar is redrawn if the
                                ; owner changed. The raise paths below repaint
                                ; anyway, but a click on the window that is
                                ; ALREADY frontmost never reaches wm_front, and
                                ; the
.region:                        ; bar still has to follow. AL/BX/CX/DX all
                                ; survive: every callee preserves them.
    cmp al, 1                   ; wm_hit's regions are 0..4 and nothing else,
    je .title_bar               ; so ONE compare splits them three ways: 1 the
    ja .chrome                  ; title bar, above it the boxes - which
                                ; .chrome sorts - and below it, 0, content
                                ; (kernel size pass 10, -6)

    ; AL = 0: content. Raise a background window; the front one gets its
    ; W_ONCLICK (if any) under the gfx lock, like W_ONKEY above.
%ifdef KERN_BIG
    mov si, bx                  ; (ui_raise's own first move)
    test byte [si+W_FLAGS+1], WF_DESK >> 8
    jnz .content_front          ; A DESK WINDOW TAKES ITS PRESS WITHOUT A
%endif                          ; RAISE (SPEC.md 11.103.4): menu_activate above
                                ; has already handed it the bar, and the front
                                ; application window keeps its place and its
                                ; pinstripes - a bare-desktop click's split
    call ui_raise               ; SI = BX = the hit window, raised and
    je .content_front           ; repainted unless it was already frontmost -
                                ; which feeds the click handler instead
.yj1:                           ; A TRAMPOLINE, and nothing else: the 8086
    jmp short .yield            ; has no near conditional jump, so a `jc`
                                ; (`short` in the source, kernel size pass 21:
                                ; .yield is in reach on every kernel, and NASM
                                ; never shrinks a jump it once relaxed - -1 on
                                ; kern_big, paired with .mup's `and` above so
                                ; that .yield and the idle ladder after it
                                ; keep their parity)
                                ; out of short range is a five-byte
                                ; inverted pair. Every branch below that
                                ; reaches HERE reaches .yield one hop on
.grow_box:                      ; (HERE, behind .yj1's jump and in short
    call ui_grow                ; reach of the region dispatch, so its `je`
    jmp .yj1              ; is two bytes and not five) in: BX = window,
                                ; CX/DX = mousedown x/y

.content_front:
    mov bp, WC_ONCLICK
    call wm_hnd
    jz .yj1                     ; window does not take clicks
%ifdef KERN_BIG
    mov [ui_dragx], cx          ; ...the point the tracking edge measures
    mov [ui_dragy], dx          ; movement against (SPEC.md 13.8.2), seeded
                                ; with the point the package is about to be
                                ; TOLD about, so its first W_ONDRAG is the
                                ; first place the pointer is not. BEFORE the
                                ; dispatch: ui_bill does not preserve CX/DX
    push cx                     ; ...and the press point banked across it, for
    push dx                     ; a DRAG the handler posts (SPEC.md 11.103.6):
%endif                          ; [ui_dragy] holds the post by then
    call gfx_lock               ; W_ONCLICK contract: CX=x, DX=y, SI=win
    push si                     ; BANKED: the handler may clobber SI (SPEC.md
    call ui_bill              ; 12.2) and ui_bill/wm_pkgcall do not save it,
    pop si                      ; so without this the arm below named whatever
                                ; the handler left - 0 lost the release, and
                                ; anything else dispatched it through a stray
                                ; offset. (CX/DX survived wm_hit/wm_top/gfx_lock)
%ifdef KERN_BIG
    pop dx
    pop cx
    cmp [ui_dragy], si          ; THE POSTED DRAG (SPEC.md 11.103.6): the
    je .qdrag                   ; handler's OSAPI_WM_DESK DRAG wrote ITS OWN
                                ; WINDOW over the seed above - a record
                                ; address, which no screen y can equal. A post
                                ; made before this W_ONCLICK was wiped by that
                                ; seed, and one naming any window but the one
                                ; PRESSED (a worker's, during another
                                ; package's handler) does not match it. BEFORE
                                ; the arm: the drag eats the release. ZF
                                ; carries the answer past gfx_unlock below
%endif
    mov [ui_armw], si           ; ...and the RELEASE is owed to this window
    mov word [ui_post], 0x0001  ; ...SAY SO once (SPEC.md 13.13), and [ui_armr]
                                ; = 0, the byte after it (the %if under the
                                ; .bss) - (SPEC.md 13.7): region 0, armed only because
                                ; W_ONCLICK actually ran. A press that merely
                                ; raised a window, or that this window refused
                                ; above, arms nothing
%ifdef KERN_BIG
.qdrag:
    pushf                       ; ZF = 1: a DRAG was posted (the two movs above
    call gfx_unlock             ; write no flag) - and gfx_unlock writes them
    popf
    jne .yj1
    test byte [si + W_FLAGS + 1], WF_DESK >> 8
    jz .yj1                     ; ...and only a DESK window's: a fullscreen
                                ; one would be clamped off its latch by the
                                ; drop's MBAR_H floor (SPEC.md 11.103.6)
    mov bx, si                  ; the title bar's own drag of the window that
    jmp short .drag             ; was PRESSED, CX/DX the press point (SPEC.md
                                ; 11.103.6); ui_track takes the lock itself.
                                ; HERE and not out of line: every byte between
                                ; .region's `je .title_bar` and its target is
                                ; a byte of a short jump's reach
%else
    call gfx_unlock
    jmp .yj1
%endif

.desk_icons:
    call dock_click             ; CX/DX; CF=1 = consumed (locks internally,
    jc .yj1                     ; SPEC.md 30) - the dock gets first look

    xor bx, bx                  ; the bare desktop: clicking it switches back
    call ui_activate            ; to Locator (SPEC.md 12) - so the bar is only
                                ; repainted when the owner really moved, and
                                ; before desk_click, whose double-click-open
                                ; may front a window and activate it in turn

    call COLD_SEG:desk_click_x  ; CX/DX = click point, no lock held; select /
    jmp .yj1                    ; double-click-open is desk.inc's business

    ; --- the chrome boxes: the press only ARMS (SPEC.md 13.5) ----------------
    ; Both boxes arm identically, so they are one body with two names rather
    ; than two that have to be kept in step. wm_hit reports AL=2/AL=3 on the
    ; FRONT window only, so there is no "which window" question here beyond
    ; the one .mup asks again at the release.
    ;
    ; The press does not act; it arms, LIGHTS THE BOX and returns. The light
    ; is SPEC.md 13.8.1, and it is the answer to the objection this comment
    ; used to record - docs/plans/completed/MOUSEUP-PLAN.md 7 declined a pressed state because
    ; arm-and-return never sees the pointer between the two edges, so a static
    ; invert stays lit while the user slides off and says the opposite of what
    ; is true. It is not static: ui_arm_trk samples the pointer once per UI
    ; pass, which is neither a loop nor a lock held across a wait.
.chrome:
    cmp al, 4
    je .grow_box                ; wm_hit reports AL=4 on the frontmost
                                ; resizable window only (SPEC.md 11.1)
.close_box:                     ; wm_hit only reports AL=2 on the front window
.min_box:                       ; ...and AL=3, likewise
    mov [ui_armw], bx           ; BX = the window, AL = wm_hit's region
    mov ah, al                  ; ...into [ui_armr], the byte after [ui_post]
    mov [ui_post], ax           ; - and the region, 2 or 3, is non-zero, which
                                ; is all [ui_post] is ever asked: SAY SO once
                                ; (SPEC.md 13.13) in the same word store
                                ; (kernel size pass 10, -2)
%ifdef KERN_BIG
    call ui_lit_on              ; ...and the arm and the picture are set in the
%endif                          ; same breath, so no pass can see one without
    jmp .yj1              ; the other


.title_bar:
    mov si, bx                  ; keep the hit window; wm_top returns in BX
    call ui_tdbl                ; the second press on THIS title bar inside
    jnc .tb_raise               ; UI_TDBLT ticks ZOOMS it (SPEC.md 11.95)
    test byte [si+W_FLAGS], WF_SIZABLE
    jz .tb_raise                ; ...if it is resizable. A fixed-layout window
                                ; has nothing to zoom into, so the press stays
                                ; an ordinary one and drags as before. BX is
                                ; still the window: ui_tdbl clobbers AX alone
    mov bp, wm_zoom
    call ui_lcall               ; out to the desktop band, or back to wherever
                                ; it was when it left
    jmp short .yield            ; and no drag: the button is still down, but
                                ; the EVT_MUP behind it is ignored by the
                                ; loop above, which acts on EVT_MDOWN alone
.tb_raise:
    call ui_raise               ; raise first (if it is not frontmost), then
.drag:                          ; drag - BX is the hit window either way
    call ui_drag                ; in: BX = window, CX/DX = mousedown x/y, and
                                ; on into .yield, which is the next line

    ; --- 3. deferred work (SPEC.md 13/21/29): OUTSIDE the gfx lock ------------
.yield:                         ; SPEC.md 10.2 - every dispatch above lands here,
    dec byte [ui_drain]         ; and the ring is asked again before the tail
    jz .tail                    ; runs. Two words of work when the queue is
    cmp byte [evq_count], 0     ; empty, which is nearly every pass. A
                                ; BYTE (events.inc's .bss): the word form read
                                ; clk_sec beside it and was never zero
    jne .evloop
.tail:
    cmp byte [mou_ptr], 0       ; the keyboard mouse's end-of-pass service
    jne .kbm_done               ; (SPEC.md 9.6.1): a press held the button so
    call far [KBFP + KBM_E_UI]  ; that whatever this pass dispatched could
.kbm_done:                      ; track it, and if nothing did, this is where
                                ; the press becomes a click.
                                ;
                                ; ONE-WAY, and that is why the test is here
                                ; (SPEC.md 9.6.1.1): [mou_ptr] is set the first
                                ; time any pointing device proves itself and is
                                ; never cleared, so on a machine with a mouse
                                ; this is retired for the boot rather than
                                ; asked 671 times a second. Unplugging the
                                ; mouse does NOT bring it back - if that is
                                ; ever wanted it is a key combination, not a
                                ; poll
    ; --- 3. deferred POSTED work, behind ONE compare (SPEC.md 13.13) ---------
    ; Every step from here to .posted_done is a flag some lock-holding caller
    ; set, and they are all the same question: HAS ANYTHING BEEN POSTED? One
    ; byte answers it, and on a quiet desktop that is the whole of this
    ; section - fifteen compares became one.
    ;
    ; CLEARED BEFORE THE WALK, NOT AFTER. A post that arrives DURING the walk -
    ; from an ISR, or from a callback the walk itself dispatches - must set the
    ; word again and be collected next pass. Clearing afterwards would drop it.
    ;
    ; OVER-SETTING IS FREE and UNDER-SETTING IS A LOST EVENT, so the tick
    ; section below sets it unconditionally (SPEC.md 13.12): a setter that
    ; forgets [ui_post] costs at most 55 ms of latency instead of a feature
    ; that silently stops working. That is the whole reason this is affordable
    ; to do across twenty-six call sites.
    xor al, al                  ; TEST AND CLEAR IN ONE INSTRUCTION, here and
    xchg al, [ui_post]          ; at the six flags below. It is smaller, it is
    or al, al                   ; faster (xchg r,m is 17 clocks against a
    jz .posted_done             ; cmp's 8 plus a mov's 10), and it is ATOMIC
                                ; against an ISR post - which is strictly
                                ; better than the order it replaces, because
                                ; SPEC.md 13.13's rule is CLEARED BEFORE THE
                                ; WALK and over-setting is free

    cmp byte [kbd_ovb], 0       ; ...and a beep the keyboard ISR asked for when
    je .ovb_done                ; the BIOS buffer overran (SPEC.md 9.8). HERE
    call kbd_ovspend            ; and not on kbm_ui's tail: that one is retired
.ovb_done:                      ; on a machine with a mouse, and typing faster
                                ; than this loop reads has nothing to do with
                                ; which pointer is fitted
    cmp word [ui_armw], 0       ; ONE compare for the PAIR below: both key on
    je .arm_done                ; this word, and it is non-zero only between a
%ifdef KERN_BIG                 ; chrome press and its release (SPEC.md 13.5.1)
    call ui_arm_trk             ; ...the held chrome box follows the pointer
                                ; (SPEC.md 13.8.1). BEFORE ui_arm_chk, which
                                ; can drop the arm this reads - and after
                                ; kbm_ui, so a keyboard-mouse press has already
                                ; posted its release and this pass lights a box
                                ; that the next pass puts straight back up
%endif
                                ; ...and a chrome press whose release was
                                ; DROPPED must not stay armed (SPEC.md 13.5):
                                ; ui_arm_chk, written here (its banner below)
    test byte [mouse_btn], 1
    jnz .arm_done                   ; still held: the release is yet to come
    cmp byte [evq_count], 0     ; a BYTE - see .yield above
    jne .arm_done                   ; ...or it is queued behind something else
%ifdef KERN_BIG
    call ui_lit_off             ; ...and the picture goes with the arm, or the
                                ; box stays inverted for the session with
                                ; nothing left that would ever put it back up
%endif
    mov word [ui_armw], 0       ; the button is up and nothing is pending, so
                                ; the release is never going to arrive
.arm_done:
%ifdef KERN_BIG
    cmp byte [wm_tarm], 0       ; ...and any window whose one-shot timer has
    je .tmr_done                ; come due (SPEC.md 13.9). One compare per pass
                                ; on a machine with none armed, which is nearly
                                ; always - and the compare is HERE, so that is
                                ; all it is. ui_timer_pass, written here
    mov byte [wm_tarm], 0       ; THE FLAG IS ITS OWN ACCUMULATOR, and that is
                                ; what keeps a live value out of a register
                                ; across the dispatch below - ui_bill
                                ; clobbers AX, BX and DI, and CX/DX are the
                                ; point it takes. A window found still armed
                                ; puts it back; a HANDLER that re-arms puts it
                                ; back by calling wm_timer, which sets it
                                ; itself, so the re-arm needs no test here at
                                ; all
    mov si, wm_wins
    mov cx, MAX_WIN
.tp_next:
    test byte [si+W_FLAGS], 1   ; used? a destroyed record is skipped before
    jz .tp_step                    ; its handler word is even read
    cmp word [si+W_TIMER], 0
    je .tp_step                    ; disarmed
    mov ax, [ticks]
    sub ax, [si+W_TIMER]
    js .tp_armed                   ; MODULAR arithmetic between two free-running
                                ; words, so the SIGN decides - sch_isr's wake
                                ; scan, SPEC.md 45.15 and 59's toast
    mov word [si+W_TIMER], 0    ; due: disarm FIRST, so the handler can re-arm.
                                ; The handler word is read UNDER the lock and
                                ; only there: armed with no handler is a legal
                                ; no-op, and costs one lock round trip rather
                                ; than a second read here (kernel size pass 11)
    push cx                     ; the loop counter and the walk cursor are the
    push si                     ; only things that must survive a callback that
    xor cx, cx                  ; can do anything a window callback can
    xor dx, dx                  ; (a timer has no point - SPEC.md 13.9)
    call gfx_lock
.tp_locked:                        ; (tests/timerrace.py's breakpoint)
    mov bp, WC_ONTIMER          ; ...AND ASKED AGAIN UNDER THE LOCK (13.9.2):
    call wm_hnd                 ; gfx_lock can block on a dying WORKER, which
    jz .tp_gone                 ; destroys this record under it and frees the
                                ; region straight after - wm_hnd's liveness
                                ; test is the one that answers that now
                                ; (SPEC.md 11.104, BR-28), and the class is
                                ; read again for the same reason (a record
                                ; re-used meanwhile is another window's)
    call ui_bill
.tp_gone:
    call gfx_unlock
    pop si
    pop cx
    jmp short .tp_step
.tp_armed:
    mov byte [wm_tarm], 1
    inc byte [ui_post]          ; ...and SAY SO once (SPEC.md 13.13)
.tp_step:
    add si, WIN_SIZE
    loop .tp_next
.tmr_done:
%endif
%ifdef FDLG_MOD
                                ; ...and on kern_small the question is not
                                ; "is a dialog up" but "is the IMAGE held",
                                ; which is SPEC.md 38.0.1: three of the four
                                ; ways a dialog goes away clear [fdlg_win]
                                ; from INSIDE the image's own callback, so a
                                ; guard on that word shuts the door on the
                                ; drop that has to follow it. Same one
                                ; compare, of a word that is 0 on a machine
                                ; that has not opened a dialog. HELD AND
    mov ax, [mod_r_fdlg]        ; ARMED, since MOD_CACHE keeps it (SPEC.md
    cmp ax, [FDFP+2]            ; 38.0.1.1): a live slot names MODR_SEG and
    jne .chk_close              ; a kept one mod_gone's, so the drop runs once
%else
    cmp word [fdlg_win], 0      ; a file dialog cancelled by its close or
    je .chk_close               ; minimize box is only HIDDEN by that route
%endif
    call COLD_SEG:fdlg_reap_x   ; (SPEC.md 38.1) - collect it here rather
                                ; than leaving the menu bar on Locator
                                ; until the user next clicks something.
                                ;
                                ; THE COMPARE IS HERE, like every other step
                                ; of this ladder (SPEC.md 38.1.1). A dialog to
                                ; pick a location is open under 1% of the time
                                ; and this ran 671 times a SECOND on an idle
                                ; desktop - a near call and a return to be
                                ; told no, which is 1% of the machine
.chk_close:
    cmp word [wm_clreq], 0      ; a package that answered "close me" is closed
    je .clr_done                ; HERE, with none of its code on the stack
                                ; (SPEC.md 75.2) - wm_close_pass (wm.inc's
                                ; banner), written here
.cl_next:
    call gfx_lock               ; ...AND THE REQUEST IS SPENT UNDER THE LOCK,
    mov bx, wm_wins             ; not before it. wm_destroy cancels a request
    mov ax, 1                   ; naming the slot it is freeing and runs with
.cl_scan:                       ; the lock held, so taking the word before the
    test [wm_clreq], ax         ; wait left exactly the interval that guard was
    jnz .cl_slot                ; written to cover. A BIT A SLOT (SPEC.md
    add bx, WIN_SIZE            ; 75.2.1), so any number of closes can wait:
    shl ax, 1                   ; BX and its bit walk the slots together, the
    jnz .cl_scan                ; lowest first
    call gfx_unlock
    jmp short .clr_done
.cl_slot:
    not ax
    and [wm_clreq], ax          ; spent BEFORE the close
    test byte [bx+W_FLAGS], 1   ; still a live record? A minimized window is
    jz .cl_spent                ; closable, so this is bit 0 and not bit 1
    call app_close_now          ; the request IS the negotiator's answer (see
                                ; wm_close_req), so it is not asked again -
                                ; app_close_win without the ask (SPEC.md
                                ; 11.104: the negotiator is a class slot, no
                                ; record word to retire). Preserves every
                                ; register
.cl_spent:
    call gfx_unlock             ; the lock again for the next, so a burst of
    jmp short .cl_next          ; closes does not hold it across all of them
.clr_done:
    xor ax, ax                  ; deferred instance launch (posted by
    xchg al, [inst_launch]      ; lock-held handlers via inst_launch_post);
    or al, al                   ; consumed before running, not after. A BYTE
                                ; since kernel size pass 13: 8 clocks less of
                                ; every idle pass, the word's second bus cycle
                                ; each way
    jz .chk_ld
    dec ax                      ; stored as kind + 1
    call app_launch             ; in: AL = kind; does its own locking
    jnc .chk_ld
    call snd_beep               ; CF = the tables are full, or the kind is at
                                ; its cap (SPEC.md 29.4.1) - the same audible
                                ; refusal ui_cmd gives the Apple-menu route.
                                ; This is the Disk window's New Window route
                                ; (fm_newwin; it was Builtins' Timer and
                                ; Bounce too until SPEC.md 14.8), and it
                                ; discarded the CF, so ten Bounces plus one
                                ; more here did nothing and said nothing -
                                ; symptom 29.4.1 exists to remove
.chk_ld:
    xor ax, ax                  ; set by files.inc's click handler, stored as
%ifdef DSK_BIGDIR               ; directory index + 1, consumed before running
    xchg ax, [ld_pending]       ; - a WORD on this build (SPEC.md 22.6.4)
    or ax, ax
%else
    xchg al, [ld_pending]       ; - a BYTE here, and the xor above leaves AH 0
    or al, al                   ; so `dec ax` and the call below are untouched
%endif
    jz .chk_assoc               ; ...and NOT .chk_pcmd: a document open posts
                                ; no package index, so skipping past the step
                                ; below on "no package pending" is skipping
                                ; the only case that can be pending
    dec ax
    call COLD_SEG:loader_run_x  ; in: AX = index; does its own locking
.chk_assoc:
%ifdef OS88_ASSOC
    cmp byte [assoc_dapp], 0xFF ; a document double-click (SPEC.md 54.4):
    je .chk_pcmd                ; find its program, load it, and hand the
    call COLD_SEG:assoc_run_x   ; document over by pull. Consumes the slot
                                ; itself, and does its own locking
%endif                          ; kern_small posts no document (SPEC.md 54.0),
                                ; so there is never a slot to consume
.chk_pcmd:
    xor ax, ax                  ; a kernel menu command posted from under
    xchg ax, [ui_pcmd]          ; the lock (ui_post_cmd, SPEC.md 13)
    call ui_cmd                 ; in: AX = CMD_*; takes its own locks, and
                                ; CMD_REBOOT never comes back. NO `jz` in
                                ; front of it: ui_cmd's own first compare
                                ; IGNORES 0 ("0 = nothing"), so the test was
                                ; asked twice - and this is behind [ui_post],
                                ; so the call is paid only on a pass that had
                                ; something posted (kernel size pass 10, -4)
.chk_fmf:
    shr byte [fm_fchk], 1       ; a file operation changed a folder, or the
    jnc .chk_cp                 ; active window changed (SPEC.md 22.8): the
                                ; FRONT window may be a Disk window owing a
                                ; refresh. One test per pass when it is
    call gfx_lock
    call wm_top                 ; not - which is nearly always, because
    mov al, 1                   ; wm_raise has usually spent the debt on the
    call COLD_SEG:fm_focus_x    ; way in. AL = 1: there is nobody here to
    call gfx_unlock             ; defer the repaint to, so fm_focus draws
.chk_cp:
    shr byte [cp_dirty], 1      ; scheduler mode changed in the Control
    jnc .chk_zones              ; Panel (SPEC.md 31.2): windows that quote
                                ; the mode - the About box's third line -
                                ; are already painted, so repaint them here,
    mov bp, wm_paint_all
    call ui_lcall               ; outside cp_onclick's held lock
.chk_zones:
    shr byte [desk_zdirty], 1   ; a volume was mounted or unmounted (26.2),
    jnc .chk_curs               ; posted for the same reason and drained in
                                ; the same pass - but it costs the drive-zone
                                ; grid and the windows over it, not the screen
                                ;
                                ; THE THREE FLAGS ABOVE ARE 0 OR 1 and nothing
                                ; else (every writer stores 1: files.inc,
                                ; menu.inc, desk_cmark, cp_repost's 0x0101),
                                ; so `shr byte [x], 1` is the test-and-clear:
                                ; CF = the flag, the byte left 0. 6 bytes and
                                ; ~29 cycles against xor/xchg/or/jz's 10 and
                                ; ~45 (kernel size pass 9, -12)
    call gfx_lock
    call COLD_SEG:desk_zones_paint_x
    call gfx_unlock
.chk_curs:
    cmp byte [cur_shchk], 0     ; which window is the pointer over, and does it
    je .curs_done               ; want a different picture (SPEC.md 7.2)? ONE
                                ; compare per pass when neither the pointer nor
                                ; the z-order moved, which is nearly always.
                                ; cur_shape_pass (mouse.inc's banner), written
                                ; HERE (kernel size pass 16): AX..DX are dead
                                ; at this step, so nothing is banked
    ; THE "NOTHING MOVED" TEST IS THE ONE ABOVE, and that is the whole of
    ; SPEC.md 7.2.2: the pass that has nothing to do - which is nearly every
    ; pass, 671 times a second on an idle desktop - pays one compare and
    ; banks nothing.
    mov byte [cur_shchk], 0
    mov cx, [mouse_x]           ; straight into wm_hit's own registers (they
    mov dx, [mouse_y]           ; went through AX/BX until size pass 9)
    call wm_hit                 ; BX = the topmost visible window over the
                                ; point (0 = none), AL = which part of it
%ifdef KERN_BIG
    cmp bx, [cur_hovw]          ; THE HOVER EDGE (SPEC.md 11.103.7): the same
    je .cs_hov                  ; answer, asked whether it CHANGED - one
    push bx                     ; compare per pass, and only a change pays the
    xchg bx, [cur_hovw]         ; far call: [cur_hovw] = the new window HERE,
    call far [DKDFP + DKD_HOVER] ; so it is current with no image too, and
    pop bx                      ; DESK.DRV's dkd_hover (SPEC.md 11.103.10)
.cs_hov:                        ; takes WF_HOVER off the OLD one (BX) and on
                                ; the new, each a desk window's, with a wake to
                                ; each. With no image the slot is mod_gone:
                                ; no desk window exists, so nothing is hovered.
                                ; CX is spent, AX is kept
%endif
    mov ah, CUR_ARROWSH
    or bx, bx
    jz .cs_set                  ; the desktop, the dock and the menu bar are
                                ; the kernel's, and the kernel points with an
                                ; arrow
    or al, al
    jnz .cs_set                 ; the title bar and its three boxes are the
                                ; kernel's too, drawn by the kernel and
                                ; clicked through the kernel - only a window's
                                ; CONTENT is the application's to dress
    mov ah, [bx + W_FLAGS + 1]  ; the high byte (SPEC.md 7.2.1), whose TOP bit
    and ah, ~WF_HIBITS & 0xFF   ; the kernel's bits are NOT a shape (SPEC.md
                                ; 11.99.2, 11.96.17) - WF_STALE, WF_NOANIM and
                                ; WF_1BPP, named once in wm.inc so a fourth
                                ; cannot be added to one mask and not this one
.cs_set:
    cmp ah, [cur_shape]
    je .curs_done               ; THE COMMON ANSWER, and the compare has to be
                                ; HERE rather than only inside cur_shape_set:
                                ; a pointer moving INSIDE the window it was
                                ; already over would otherwise pay a
                                ; gfx_lock/gfx_unlock pair per move for a
                                ; shape that did not change - which is
                                ; PERFORMANCE.md Part 9 Set 4's 21.8%, the
                                ; single most expensive thing in this kernel,
                                ; charged to every mouse move on every
                                ; machine. It also leaves a window in which
                                ; the arrow is off the glass, which is how it
                                ; was caught: the no-regression A/B against a
                                ; reference kernel found the pointer MISSING
                                ; from 5 of 18 captured frames
    mov al, ah
    mov bp, cur_shape_set       ; cur_shape_set draws, so it needs the lock -
    call ui_lcall               ; and this is a .yield caller, which holds
                                ; none. ui_lcall is the lock/call/unlock
                                ; triple in six bytes; BP is spent on it
.curs_done:                     ; ...the z-order moved, which is nearly always -
                                ; and it belongs HERE rather than in the mouse
                                ; ISR because the UI task is the only mutator.
                                ; The flag is now set by whatever MOVED the
                                ; pointer as well (SPEC.md 7.2.1.1), which is
                                ; what makes this a byte compare instead of
                                ; three word compares behind a call
                                ; of wm_zord and the window rects, so wm_hit
                                ; answers from it with no lock and no race
    ; --- 3a. THE TIME-DRIVEN STEPS, BEHIND ONE COMPARE (SPEC.md 13.12) --------
    ; Everything below this line is driven by the CLOCK rather than by an
    ; event, and the system tick is 18.2 Hz against a loop that runs about 750
    ; times a second - so on forty passes out of forty-one there is, by
    ; construction, nothing for any of it to do. One `[ticks]` compare says so.
    ;
    ; It is worth a whole section of its own because clk_tick alone measured
    ; 633 cycles a pass - 10% of the machine - to discover that no tick had
    ; elapsed, most of it a 16-bit MUL scaling a delta of zero.
    ;
    ; COALESCING IS A FEATURE HERE, not a cost: a toast appearing, or a
    ; hotplug edge advancing, up to 55 ms late is not observable - which is
    ; exactly why these and not the posted flags above, where 55 ms of latency
    ; WOULD show (a held chrome box lagging the pointer, a cursor shape lagging
    ; a window edge).
    ;
    ; [clk_dirty] WAS DRAINED HERE and is not any more (SPEC.md 37.94). It was
    ; the same argument - holding an arrow steps the clock on every repeat, and
    ; the tick wrote the RTC once instead of once per step - but the Control
    ; Panel's CLOSE coalesces harder still, once a session, and it is a moment
    ; the user chose rather than one the machine asks itself about 18.2 times a
    ; second. The write half went with it, into CTRL.DRV.
.posted_done:
    mov ax, [ticks]
    cmp ax, [ui_lastt]
    je .idle                    ; no tick since the last pass: nothing below
    mov [ui_lastt], ax          ; can have become true
    inc byte [ui_post]          ; ...and SWEEP the posted flags on the tick, so
                                ; a setter that forgets to say so is 55 ms late
                                ; rather than never seen (SPEC.md 13.13)

.chk_toast:
    call toast_pass             ; put a staged toast up, or take an expired
                                ; one down (SPEC.md 59). The ONE place either
                                ; edge is drawn - toast_show is reachable from
                                ; a lock-holding callback, a worker holding
                                ; nothing, and kernel code
%ifdef DOCK_OPT
    call dock_pass              ; a pointer resting on a HIDDEN strip's line
                                ; opens it, and one that left an open strip
                                ; closes it (SPEC.md 30.6) - one byte compare
                                ; on a machine that does not hide its strip.
                                ; A tick-coalesced step for the toast's reason:
                                ; a dwell measured in ticks cannot
                                ; tell 55 ms of lateness from none
%endif
    ; --- 4. the clock: keep time always, draw only when something changed ----
    ; Taking the gfx lock blinks the cursor, and that blink IS the flicker
    ; the "seconds in menu bar" setting exists to remove - so the lock is
    ; taken only when the bar's text really changed (mask bit 1), or when a
    ; Date/Time page is on screen and wants its seconds (SPEC.md 13/37).
.clock:
    call mou_hotplug            ; a mouse plugged in after boot gets its
                                ; reset edge (SPEC.md 9.4); one cmp per pass
                                ; once any packet has ever arrived
%ifdef KBD_DIAG
    call kbg_tick               ; KBDDIAG=1 (SPEC.md 9.8.1): the panel, live
%endif
%ifdef MOU_DIAG
    call mdg_tick               ; MOUDIAG=1 only: KEEP the table live (SPEC.md
%endif                          ; 9.9.6). Its irq/pkt/b0 columns count what the
                                ; USER does after the desktop is up, and drawn
                                ; once at the end of kmain they would every one
                                ; of them read zero on the machine the question
                                ; is about
    call clk_tick               ; AL: bit0 = a second passed, bit1 = the bar
    mov bl, al                  ; text changed - and ZF = (AL = 0) already,
%ifdef KERN_BIG                 ; clk_tick's last ALU op being on AL
    jnz .clk_sec                ; ...and EVERY tick while [cp_tickp] names a
    cmp byte [cp_tickp], CP_ITEMS ; DRIVER's page record, which it does only
    jb .idle                    ; while that page publishes DSV_CPTICK (SPEC.md
.clk_sec:                       ; 31.9.4): CTRL.DRV halves it to ~9 Hz. Any
%else                           ; other desktop pays this one compare. AL = 0
    jz .idle                    ; here, so the bar is not touched
%endif
    call wm_fs_vis              ; fullscreen (SPEC.md 11.2): the bar and any
    jc .idle                    ; Date/Time page are covered - time is kept,
                                ; nothing is drawn. The predicate, 39.17.1
%ifdef KERN_BIG
    cmp byte [blk_sv], 0        ; ...and a SAVER SESSION covers them the same
    jne .idle                   ; way (SPEC.md 79.5). It is the same two
                                ; instructions for the same reason and it is
                                ; not tidiness: the bar cell is re-lettered
                                ; once a minute and nothing in a saver mode
                                ; erases it reliably, so a machine left all
                                ; night would burn the one static bright
                                ; patch this whole feature exists to prevent.
                                ; ss_stop_x's wm_paint_all is what puts the
                                ; right time back on the way out
%endif
    test al, 2
    jnz .clk_lock
    call COLD_SEG:cpf_cp_tick_due ; CF = 1: a live Date/Time page is showing
    jnc .idle
.clk_lock:
    call gfx_lock
    test bl, 2
    jz .clk_cp
    call menu_bar_clock         ; the menu bar cell (SPEC.md 12.1)...
.clk_cp:
    call COLD_SEG:cpf_cp_tick   ; ...and an open Date/Time page (SPEC 31.5),
    call gfx_unlock             ; which is a no-op unless one is showing

    ; --- 5. give everyone else a slice ----------------------------------------
.idle:
%ifndef NOUIBLOCK
    ; --- THE LOST WAKEUP (SPEC.md 8.1.2.3) ---------------------------------
    ; An ISR that fires while this pass is running has already delivered its
    ; event and set [sch_uiwake]; sleeping now would sit on it until the tick.
    ; The test and task_sleep's T_STATE store have to be ONE critical section
    ; or the race just moves - so IF=0 spans both, and the byte is spent on
    ; the far side of it whichever way we went.
    ;
    ; It is a dedicated byte and NOT [ui_post], which looks like it should
    ; serve: .posted_done sets [ui_post] on every tick, for the NEXT pass to
    ; sweep, and a tick pass therefore always reaches here with it set - so
    ; this would never sleep at all.
    pushf
    cli
    cmp byte [sch_uiwake], 0
    jne .woke                   ; something arrived during the pass: go round
    mov ax, 1                   ; BLOCK until the next tick (SPEC.md 8.1.2.2),
    call task_sleep             ; and sooner than that if an ISR wakes us. The
                                ; loop went round 1,134 times a second to find
                                ; nothing to do 56 times in 57; it now goes
                                ; round 17.9 times and the machine spends 97.2%
                                ; of an idle desktop HALTED. task_sleep is the
                                ; whole mechanism - no new scheduler primitive:
                                ; sch_isr's wake scan is the tick wake, and
                                ; sch_wake_ui is the early one
.woke:
    mov byte [sch_uiwake], 0    ; spent - still under IF=0, so a wake posted
    popf                        ; after this is a wake the NEXT .idle sees
%else
    call task_yield             ; `make NOUIBLOCK=1` - the spin, for the A/B
%endif
    jmp .loop

; -----------------------------------------------------------------------------
; ui_bill - dispatch a WINDOW CALLBACK, billed (SPEC.md 8.1/34.3)
; in:  SI = window, BP = the handler's offset in that window's segment,
;      AX/BX/CX/DX = whatever that handler's own contract says
; out: nothing; the payload does NOT come back
; clobbers: AX, BX, CX, DX, DI (and whatever the handler clobbers)
;
; W_ONKEY, W_ONCLICK, W_ONMOUSEUP and the app menu's AM_ONCMD have the
; identical ENVIRONMENT - UI task, gfx lock held, billed to the owning
; instance, with the dispatched instance stamped for sound grants
; (SPEC.md 34.3) - and differ only in which registers carry the payload. So
; this is the one body rather than three that have to be kept in step; it was
; ui_ptcall, which was already two of them.
;
; THE PAYLOAD IS BANKED ON THE STACK AND READ BACK THROUGH BP, because
; task_cycles answers in DX:AX and inst_win_owner takes BX. `[bp+n]` addresses
; SS, and SS IS the stack - this is the one place in the kernel where that is
; what is wanted rather than the trap CLAUDE.md warns about. CX survives all
; three calls (inst_win_owner "clobbers nothing else", task_cycles "DX:AX...
; clobbers nothing else", snd_disp_set "clobbers: nothing") and is never
; banked.
;
; The caller checks the handler is non-zero. BP is the offset because that is
; what wm_pkgcall wants and what the record already holds.
;
; Stack: +4 bytes deeper at the moment a package callback runs, against
; STK0_SIZE 512 and SPEC.md 2.1's measured 246-byte watermark - it was +8
; until the start stamp took over the payload's own slots (kernel size pass 10).
; -----------------------------------------------------------------------------
ui_bill:
    push bp                     ; the handler...
    push ax                     ; ...and the three payload registers the stamp
    push bx                     ; shuffle destroys: AX and DX (task_cycles),
    push dx                     ; BX (inst_win_owner's input)
    mov bx, si
    call inst_win_owner         ; DI = the owning record, 0 = unowned window
    push di
    push word [snd_inst]        ; stamp the dispatched instance for sound
    call snd_disp_set           ; grants made inside the handler (SPEC 34.3)
    call task_cycles            ; DX:AX = start stamp
    mov bp, sp
    xchg ax, [bp+8]             ; the payload back, off SS, and the START
    xchg dx, [bp+4]             ; STAMP banked in the two slots it leaves -
    mov bx, [bp+6]              ; lo where AX was, hi where DX was, so it
    mov bp, [bp+10]             ; needs no pushes of its own (kernel size
                                ; pass 10, -4, and 4 bytes shallower)
    call wm_pkgcall             ; SI = window, BP = the handler
    pop word [snd_inst]         ; the outer dispatch's stamp, back
    pop di
    pop dx                      ; the stamp: hi...
    pop ax                      ; (BX's slot, dead)
    pop ax                      ; ...and lo
    pop bp
    or di, di
    jz .out
    call inst_charge
.out:
    ret

; -----------------------------------------------------------------------------
; ui_arm_chk - drop a chrome arm whose release will never arrive (SPEC.md 13.5)
; in:  [ui_armw] non-zero - THE CALLER TESTS IT (one compare for this and
;      ui_arm_trk both), so this body does not
; out: nothing (all registers preserved; flags clobbered)
;
; A full ring (16 records) loses its OLDEST input (SPEC.md 10.1), so a
; release can still be lost, and ui_drag,
; ui_grow and fm_drag each carry the same fallback in as many words - "the
; EVT_MUP was dropped (queue full) - the level still says so". Here the failure
; is worse than a stuck drag: an arm nobody spends would be fired by the NEXT
; unrelated release, on whatever window happened to be under it.
;
; THE QUEUE TEST IS NOT DECORATION, and it is the whole reason this routine can
; sit anywhere in the ladder. Without it:
;
;   - the keyboard mouse could never close a window. kbm_ui posts the EVT_MUP
;     at the end of the very pass that armed (SPEC.md 9.6.1), so a level-only
;     check running after it sees bit 0 already clear and throws the arm away
;     before the release it just queued can be popped.
;   - a real mouse would lose the release intermittently: anything queued ahead
;     of it means this runs with the button already up and the EVT_MUP still in
;     the ring.
;
; With it, the case that would depend on ordering is exactly the case the queue
; is non-empty in - so ui_arm_chk before or after kbm_ui is the same routine.
; It is placed after only because that is the order the two were written in.
;
; One compare per pass when nothing is armed, which is nearly always.
; -----------------------------------------------------------------------------
; (WRITTEN IN ui_task's .arm_done step, its one call: kernel size pass 16)

%ifdef KERN_BIG
; -----------------------------------------------------------------------------
; ui_timer_pass - fire any window whose one-shot timer is due (SPEC.md 13.9)
; in:  [wm_tarm] non-zero - THE CALLER TESTS IT, so this body does not
; out: nothing
; clobbers: AX, BX, CX, DX, SI, DI, BP - an internal step of ui_task's
;           deferred ladder, which keeps nothing in a register across it
;
; [wm_tarm] is the whole cost on a machine with nothing armed: one compare a
; pass, ui_arm_chk's shape. The flag is set by every arm and CLEARED HERE when
; the walk finds nothing still armed, so it can be stale (one wasted walk) and
; never missing (a timer that never fires) - the only direction that matters.
;
; USED, not visible (13.9's third rule): a minimized app's timer still fires
; and its handler asks OSAPI_WM_GEOM if it cares, because a visible-gate
; stalls a background job silently and leaves nothing pointing at why. It is
; also what makes this safe against a freed package segment - wm_destroy
; writes W_FLAGS = 0, so a dead record is skipped before its handler is read.
;
; THE DEADLINE IS CLEARED BEFORE THE DISPATCH so a handler may re-arm, which
; is what a blinking caret is; clearing after would silently cancel it.
; -----------------------------------------------------------------------------
; (WRITTEN IN ui_task's .tmr_done step, its one call: kernel size pass 16)

; -----------------------------------------------------------------------------
; ui_arm_trk - track the pointer under a held chrome box (SPEC.md 13.8.1)
; in:  [ui_armw] non-zero - THE CALLER TESTS IT, so this body does not
; out: nothing
; clobbers: AX, BX, CX, DX, SI, DI, BP - an internal step of ui_task's ladder;
;           it falls into ui_lit_on, which must stay the next routine
;
; THIS IS THE WHOLE OF THE TRACKING, AND IT IS NOT A LOOP. docs/plans/completed/MOUSEUP-PLAN.md
; 7 declined the down state because arm-and-return never observes the pointer
; between the two edges, and offered only 3's spin-and-track to fix it - which
; pays all three of the costs arm-and-return was chosen to avoid. The third way
; is that the UI task ALREADY comes back once a pass: the pointer is sampled
; here, in the deferred ladder beside ui_arm_chk, with no gfx_unlock/yield/lock
; round trip, nothing held across a wait and no pacing to get wrong (7.1.3).
;
; One compare per pass when nothing is armed, which is nearly always - the same
; compare and the same argument as its neighbour above.
;
; It asks the question SPEC.md 13.5's release asks, one pass early: does wm_hit
; at the live pointer still answer THIS window and THIS region? The two tests
; are deliberately the same, so what is lit is exactly what would fire.
; -----------------------------------------------------------------------------
ui_arm_trk:                     ; ui_task tests [ui_armw] before calling
    mov cx, [mouse_x]
    mov dx, [mouse_y]
    cmp byte [ui_armr], 0
    jne .chrome                 ; region 0 is a package's press: no
                                ; kernel-drawn box, and 13.7's contract is that
                                ; the package decides identity - so it is TOLD
                                ; the point and decides (SPEC.md 13.8.2)
    cmp cx, [ui_dragx]
    jne .pmoved
    cmp dx, [ui_dragy]
    je .ret
.pmoved:
    mov [ui_dragx], cx          ; banked BEFORE the dispatch, so a handler that
    mov [ui_dragy], dx          ; takes longer than a mouse packet does not
                                ; come straight back on the same point
    mov si, [ui_armw]
    test byte [si + W_FLAGS], 2 ; the window can have gone between two passes -
    jz .ret                     ; a package worker reaching inst_task_die, or a
                                ; second window destroyed inside W_ONCLICK.
                                ; wm_destroy does not clear W_ONDRAG any more
                                ; than it clears W_ONMOUSEUP, and this path has
                                ; no wm_hit in front of it either, so this test
                                ; is the ONLY thing between here and a dispatch
                                ; through a freed record (SPEC.md 13.7's rule,
                                ; and its reasoning transfers exactly)
    mov bp, WC_ONDRAG
    call wm_hnd
    jz .ret                     ; the package never asked for tracking, which
                                ; is every shipped package but Calculator
    jmp ui_rdown.lock           ; lock, bill, dispatch, unlock: ui_rdown's own
.ret:                           ; three lines (kernel size pass 14, -6)
    ret
.chrome:
    call wm_hit                 ; BX = window, AL = region
    cmp bx, [ui_armw]
    jne ui_lit_off
    cmp al, [ui_armr]
    jne ui_lit_off              ; the other box on the same title bar counts as
                                ; off, exactly as it does at the release - and
                                ; ON is the next line, ui_lit_on. Nothing is
                                ; saved: ui_task's ladder keeps nothing in a
                                ; register across this, so the four pushes and
                                ; their two exits were 32 bytes of nothing
                                ; (kernel size pass 9)
.fall:

; -----------------------------------------------------------------------------
; ui_lit_on / ui_lit_off - draw or un-draw the held box (body: ui_lit_go)
; in:  nothing - each entry pushes AX and loads its own state (0 or 1) into AL
;      for ui_lit_go, which is what keeps AL free at the four call sites
; out: nothing; all registers preserved (flags clobbered)
;
; DRAWS ONLY WHEN THE STATE CHANGES, which is what makes ui_arm_trk affordable:
; a pointer sitting still inside a held box costs a compare a pass and no
; pixels at all.
;
; It is the one place in the kernel that inverts a control by XOR rather than
; by drawing it down (SPEC.md 13.8's rule), because the chrome boxes are not
; os88ui_btn's - they are an 11x11 box with no label, laid down inline as part
; of the title bar. The hazard that rule exists to avoid is answered directly
; instead: wm_chrome_relit re-applies [ui_armlit] on every title draw, so the
; glass and the byte cannot part and the XOR here is always the difference
; between two states that are both really on screen.
;
; BP is kept. The lock is taken HERE rather than by the callers
; because all four are in
; the UI task's lock-free stretches - the press before it dispatches, the
; deferred ladder, ui_arm_chk - and one of them (the release) runs a few
; instructions before taking the lock for the action itself.
; -----------------------------------------------------------------------------
ui_lit_on:
    push ax
    mov al, 1
    jmp short ui_lit_go
%if ui_lit_on - ui_arm_trk.fall != 0
  %error "ui_arm_trk falls into ui_lit_on: nothing may sit between them"
%endif
ui_lit_off:
    push ax
    xor al, al
ui_lit_go:
    push bx
    push cx
    push dx
    push si
    push di                     ; ...for wm_chrome_clip's DI
    mov si, [ui_armw]
    or si, si
    jz .none
    mov ah, [ui_armr]           ; the region, loaded ONCE: THV_CRECT's AH
    or ah, ah                   ; below, and tested here (kernel size pass 21,
    jz .none                    ; -3) - region 0: nothing was ever drawn
    test byte [si+W_FLAGS], 2
    jz .none                    ; the window has gone, and its pixels with it
    cmp al, [ui_armlit]
    je .out                     ; already in that state
    mov [ui_armlit], al         ; (AH is still the region: nothing above it
                                ; writes AH, and kret_di puts the caller's
                                ; AX back)
    call gfx_lock               ; ...the lock FIRST: the clip below is armed
    call far [thv + THV_CRECT]  ; inside it. AX,BX,CX,DX = the box interior:
                                ; winmod.inc's door, wmz_crect_b at rest
                                ; (SPEC.md 76.14.4)
    mov di, si                  ; THE INVERSION, CLIPPED to what of its window
    call wm_chrome_clip         ; shows. A front window's box is never
    jc .unl                     ; covered, and that was the only box there
    call gfx_xor_fill           ; was; Windows' buttons are on EVERY window
.unl:                           ; and act without a raise (SPEC.md 76.14.5),
    call gfx_unlock             ; so a held one can be on a title bar another
    jmp short .out              ; window half covers - and an unclipped XOR
                                ; would invert the covering window's pixels.
                                ; wm_chrome_clip arms this window's frame
                                ; less everything above it; on the front one
                                ; it arms nothing (wm_obscured says so
                                ; first), so the Mac box pays a test. CF = 1
                                ; is "wholly covered": nothing is drawn, and
                                ; gfx_unlock disarms the region. It was
                                ; ui_lit_xor through ui_lcall (kernel size
                                ; pass 12, -1)
.none:
    mov byte [ui_armlit], 0     ; nothing is lit and nothing can be, so the
.out:                           ; byte must say so - it is what the next XOR
    jmp kret_di

%endif                          ; KERN_BIG - SPEC.md 13.8.1/13.8.2/13.9

; -----------------------------------------------------------------------------
; ui_lcall - call the near routine at BP with the gfx lock held around it:
; `call gfx_lock / call X / call gfx_unlock` in six bytes a site where it was
; nine (kernel size pass 8). Tail-jump it for the `jmp gfx_unlock` shape.
; in:  BP = the routine, which may take no input in BP; every other register
;      as the routine takes them
; out: the routine's register outputs (gfx_lock and gfx_unlock preserve every
;      register and spend the flags, exactly as at every site this replaced);
;      BP is the routine's address
; -----------------------------------------------------------------------------
ui_activate:                    ; ...and its one PRELUDE: menu_activate for
    call menu_activate          ; BX (0 = Locator), then the bar redrawn under
    jc .draw                    ; the lock ONLY if the owner changed (CF = 1).
    ret                         ; Both presses spelled it out (kernel size
.draw:                          ; pass 10, -7). AL, BX, CX and DX survive;
    mov bp, menu_draw_bar       ; BP is spent. FALLS INTO ui_lcall, which must
.fall:                          ; stay the next line
ui_lcall:
%if ui_lcall - ui_activate.fall != 0
  %error "ui_activate falls into ui_lcall: nothing may sit between them"
%endif
    call gfx_lock
    call bp
    jmp gfx_unlock

; -----------------------------------------------------------------------------
; ui_raise - front a pressed window unless it is frontmost already
; in:  BX = the window a press landed on (wm_hit's answer)
; out: SI = BX = that window, and ZF = 1 it WAS frontmost - nothing done, AL,
;      CX and DX untouched - or ZF = 0 it has been raised (wm_front under the
;      lock, CX/DX preserved, AL not)
; clobbers: BP
;
; The left button's content and title-bar presses and the right button's
; press asked this question three times over, seventeen bytes a copy (kernel
; size pass 10, -15 net).
; -----------------------------------------------------------------------------
ui_raise:
    mov si, bx                  ; keep the hit window; wm_top returns in BX
    call wm_top                 ; (AL, CX and DX survive it)
    cmp bx, si
    mov bx, si                  ; the hit window back (a mov sets no flag)
    je .ret
    mov bp, wm_front
    call ui_lcall               ; raise + repaint, which spends the flags...
    test sp, sp                 ; ...so ZF = 0, raised, is said here
.ret:
    ret

; -----------------------------------------------------------------------------
; ui_rdown - act on one EVT_RDOWN: the context-menu path (SPEC.md 12.4/13)
; in:  CX = x, DX = y of the press (ui_task loads them from [ui_ev])
; out: nothing
; clobbers: AX, BX, CX, DX, SI, DI, BP (internal helper of the UI task, and BP
;           is the handler on SPEC.md 13.11's path - the same register the
;           left button's .content_front loads, in the same task)
;
; Deliberately far narrower than the mouse-down ladder above, and it shares
; none of it. Three things it must NOT do, each one a bug waiting to happen:
;
;   - stamp [ui_click_t]. Binding. The double-click detectors of SPEC.md
;     22/26 compare a stored tick against that word, so a right-press that
;     stamped it would let a right-click followed within 9 ticks by a left
;     click on the same row read as a double-click and launch a package the
;     user never opened. (fm_rclick keeps the other half of that rule: it
;     moves FS_SEL without touching FS_CLKT.)
;   - reach dock_click. A dock tile toggles minimize; a right-press must
;     not. It reaches dock_rclick instead (SPEC.md 30.2), which is the right
;     button's own, much smaller routine and shares only the hit test. The
;     bare desktop and desk_click stay out altogether - there is nothing
;     there a right button should mean, and activating Locator would move a
;     focus the press did not have to.
;   - open anything on a background window. It raises it and stops: the
;     popup always belongs to the window you can already see.
;
; The bar is skipped whole, clock cell included. Of the WINDOWS a package one
; answers only if it INSTALLED a right-click handler (SPEC.md 13.11, and
; wm_create installs none), and otherwise only a file-manager one does - the
; ones carrying fm_menus - so no existing package's window changes behaviour
; and no shipped .o88 needs rebuilding.
; -----------------------------------------------------------------------------
ui_rdown:                       ; CX = press x, DX = press y, loaded by
                                ; ui_task's `.rdown` before fdlg_grab, which
                                ; preserves them. NO [ui_click_t] store - see
                                ; above.
    call wm_fs_vis              ; a fullscreen window (SPEC.md 11.2) owns the
    jc .hit                     ; bar's rows like any other point (39.17.1)
    cmp dx, MBAR_H
    jae .hit                    ; the menu bar has no right-button behaviour
%ifdef KERN_BIG
    cmp cx, [vid_pw]            ; ...but only where there IS a bar (39.16.2)
    jae .hit
%endif
    ret
.hit:
%ifdef DOCK_OPT
    cmp byte [dock_up], 0       ; an OPEN hidden dock answers first, over the
    je .whit                    ; windows (SPEC.md 30.6.1)
    call dock_rclick
    jc .ret
.whit:
%endif
    call wm_hit                 ; BX = window hit (0 = none), AL = region
    or bx, bx
    jz .strip                   ; no window: the dock gets the press, and the
                                ; bare desktop gets nothing (SPEC.md 30.2)

    call ui_raise               ; a background window: raise it and stop -
    jne .ret                    ; wm_front activates it too, so the bar
                                ; follows. AL, the region, survives a window
                                ; that was already frontmost
.front:
    or al, al
    jnz .ret                    ; title bar, close/minimize/grow box: the
                                ; chrome has no context menu

                                ; A WINDOW THAT ASKED FOR THE RIGHT BUTTON
                                ; ITSELF (SPEC.md 13.11) gets it before any of
    mov bp, WC_ONRCLICK         ; the below, and instead of it: the handler is
                                ; a record word, so a window that never
                                ; installed one costs this path one read. BX
                                ; is already SI - the compare above is what
                                ; brought us here - so wm_rch_slot's input is
                                ; loaded and there is nothing to set up
    call wm_hnd                 ; (SI = BX, SPEC.md 11.104)
    jz .ctxwin
.lock:                          ; (ui_arm_trk's drag dispatch joins here)
    call gfx_lock               ; W_ONCLICK's environment exactly - CX = x,
.bill:                          ; DX = y, SI = window, billed to the owning
    call ui_bill                ; instance (CX/DX survived wm_hit/wm_top)
.ctx_done:                      ; and NOTHING ELSE sees this press: a package
    jmp gfx_unlock              ; that takes the right button owns it whole,
                                ; the way it owns the left one
.ctxwin:
    cmp word [si + W_SEG], 0    ; a kernel window whose set is fm_menus -
    jne .ret                    ; the OFFSET alone is not identity: a
    cmp word [si + W_MENUS], fm_menus
    jne .ret                    ; package's org-0 W_MENUS can collide with
                                ; it numerically (SPEC.md 12.3)

    call gfx_lock
    call COLD_SEG:fm_rclick_x   ; select + track the popup: UNBILLED, exactly
    jc .ctx_done                ; like menu_track (SPEC.md 13) - the dwell
                                ; time of a held button is nobody's CPU cost

    mov bp, ui_rcmd             ; the command itself gets the W_ONCLICK
    jmp short .bill             ; treatment VERBATIM (SPEC.md 8.1/12.2):
                                ; ui_bill IS that treatment, and a kernel
                                ; window's handler is a near `.cold` offset
                                ; that wm_pkgcall reaches through wm_cbd. It
                                ; was a second hand-rolled copy of ui_bill's
                                ; stamp-and-charge bracket around a far call
                                ; to fm_rcmd_x (kernel size pass 9, -26)
.ret:
    ret

.strip:
%ifdef OS88_SHORTCUTS
    call dock_rclick            ; the dock first, as before...
    jc .ret
    call COLD_SEG:sc_rclick_x   ; ...and a SHORTCUT's menu (SPEC.md 26.8.5)
    ret
%else
    jmp dock_rclick             ; CX/DX; CF = 1 = consumed (locks internally,
                                ; SPEC.md 30.2). CF is nobody's answer here -
                                ; the desktop's case IS "do nothing"
%endif

; -----------------------------------------------------------------------------
; ui_rcmd - run the command fm_rclick latched, as a kernel window's handler
; in:  nothing ([fm_rcmdid], [fm_cmdwin] and [fm_vp] set by fm_rclick); SI =
;      the window; gfx lock HELD, UI task, billed by ui_bill around it
; out: nothing; clobbers everything fm_docmd does, which ui_bill allows
;
; It replaced files.inc's fm_rcmd_x, a register bracket and a far return round
; the same three lines: ui_bill banks what it needs on the stack, and
; wm_pkgcall's `.near` arm calls a
; kernel window's handler through wm_cbd's near `call bp` - so the handler is
; a `.cold` offset and ends in a near `ret`, which fm_docmd's own is.
; -----------------------------------------------------------------------------
section .cold
ui_rcmd:
    mov bl, [fm_rcmdid]
    xor bh, bh
    jmp fm_docmd
section .text

; -----------------------------------------------------------------------------
; ui_tdbl - was this title-bar press the second half of a double-click?
; in:  SI = the window the press landed on; [ui_click_t] = its birth tick
; out: CF = 1 double-click (and the pair is spent), CF = 0 first click (and
;      it is recorded)
; clobbers: AX
;
; The same shape as the double-click detectors of SPEC.md 22/26/38, and for
; the same three reasons. It compares the clicks' BIRTH ticks (EV_C) and not
; [ticks], so two presses queued either side of something slow - a mount, a
; package load - cannot collapse into a pair they never were. It keys on the
; WINDOW as well as on the time, so a press on one title bar followed by a
; press on another is two first clicks rather than a maximize of the second.
; And a completed pair is SPENT, so a third press starts a fresh pair instead
; of maximizing again on every press of a held-down triple.
;
; A window pointer is never 0, so 0 is the "nothing recorded" sentinel - and
; .bss arrives zeroed (the overlay note in kernel.asm), so the machine's very
; first title-bar press takes .first like any other. A SPENT pair stores the
; delta it measured instead, which is below UI_TDBLT and so no more a window
; pointer than 0 is: every value below wm_wins reads "nothing recorded".
; -----------------------------------------------------------------------------
ui_tdbl:
    mov ax, [ui_click_t]
    sub ax, [ui_tclkt]          ; wrap-safe - the difference is what matters,
                                ; and it is taken FIRST, for both arms below
    cmp si, [ui_tclkw]
    jne .first                  ; a different window: this is a first click
    cmp ax, UI_TDBLT
    jae .first                  ; too slow: it restarts the pair below
    mov [ui_tclkw], ax          ; SPENT: the delta, below UI_TDBLT, and so no
    ret                         ; window's pointer - a 3-byte accumulator store
                                ; for the 6-byte immediate 0 (kernel size pass
                                ; 18, -3). CF = 1 is still the `cmp`'s
.first:
    add [ui_tclkt], ax          ; old + (new - old): THIS press's tick, out of
                                ; the delta both arms hold, where a reload and
                                ; its store were 6 bytes (kernel size pass 21,
                                ; -2). AX is the documented clobber either way
    mov [ui_tclkw], si
    clc
    ret

; -----------------------------------------------------------------------------
; ui_drag - title-bar drag: XOR outline follows the mouse, window moves on
;           release (SPEC.md 13 - the ordering below is binding)
; in:  BX = window ptr, CX = mousedown x, DX = mousedown y
; out: nothing; window's W_X/W_Y updated (clamped: title bar fully on screen),
;      and the union of the old and new rects repainted (wm_paint_dmg) IF it
;      moved
; clobbers: AX, BX, CX, DX, SI, DI (internal helper of the UI task)
;
; The gfx lock is only released while the outline is erased: XOR draw/erase is
; self-inverting only if nothing touches the covered pixels in between, and
; the background tasks repaint the instant the lock drops. The release path
; runs entirely under the lock already held - re-locking would deadlock.
;
; **A drag that did not move the window repaints nothing**, and that is not a
; micro-optimisation: clicking a background window's title bar to focus it
; comes through here, and the caller has ALREADY repainted everything to
; raise it (.title_bar's wm_front). Repainting again on release made every
; focus change cost two full screen redraws - visible as a double flash, and
; on a 4.77MHz machine as a wait. The outline is XOR-erased before the clamps
; below, so when neither coordinate changes the screen is already correct.
; -----------------------------------------------------------------------------
; -----------------------------------------------------------------------------
; ui_track - the XOR-outline tracking loop ui_drag and ui_grow SHARE (size
;            pass 4: it was written out twice, word for word bar the step)
; in:  BX = window, CX/DX = the press point, SI = the per-pass STEP (a near
;      proc that turns [mouse_x]/[mouse_y] into ui_curx/cury/dragw/dragh; it
;      may clobber AX/BX/CX/DX and must keep SI), DI = W_X for a drag (the
;      origin is the window's POSITION) or W_W for a grow (its SIZE)
; out: the outline ERASED and the gfx lock HELD; AX..DX, DI clobbered
; SI survives the loop because every routine in it preserves it: gfx_lock,
; gfx_unlock, kbm_pollm, task_yield and evq_mup clobber flags only, and
; ui_drag_xor only AX..DX.
; -----------------------------------------------------------------------------
ui_track:
    push si                     ; the step routine, wanted by the loop
    push ds
    pop es
    cld
    lea si, [bx + di]           ; drag: orig = the position; grow: the size
    mov di, ui_dragwin          ; the window and the mousedown point, the
    mov ax, bx                  ; three words in front of ui_origx (the %if
    stosw                       ; under the .bss), by STOSW - so DI arrives
    xchg ax, cx                 ; at ui_origx with no load of its own, where
    stosw                       ; three stores and that `mov di` were 15
    xchg ax, dx                 ; bytes (kernel size pass 21, -5). CX and DX
    stosw                       ; are spent: the loop reads the point back
                                ; out of [ui_startx]/[ui_starty]
    movsw                       ; ui_origx
    movsw                       ; ui_origy
    call wm_bank4               ; ...and the outline starts on the window
    pop si                      ; rect: ui_curx, ui_cury, ui_dragw, ui_dragh
                                ; from W_X, W_Y, W_W, W_H - DI is ui_curx now,
                                ; and wm.inc's banker copies the four (kernel
                                ; size pass 15; pass 9 had made six load/store
                                ; pairs two movsw and a rep). DI and ES are
                                ; spent: both callers reload what they use

    call gfx_lock
    call ui_drag_xor            ; draw the outline (VRAM-direct, SPEC.md 32:
                                ; a transient overlay, XOR-erased before
                                ; the lock drops - SPEC.md 32 has no back
                                ; buffer any more)
.track:
    ; The linger below stretches each pass to a whole tick, so the button is
    ; tracked by EDGE, not level: the ISR queues every press/release, and a
    ; release + fast re-press inside one pass must still end the drag (the
    ; re-press stays queued and is dispatched as a fresh click afterwards).
    mov di, ui_ev
    call evq_mup                ; ...and ANYTHING ELSE is dropped on the floor
    jnc .release                ; inside it (SPEC.md 74.1.1), the wake among
                                ; them owed back through wm_wake_eaten
    test byte [mouse_btn], 1    ; fallback: the EVT_MUP was dropped
    jz .release                 ; (queue full) - the level still says so
    call ui_drag_xor            ; erase...
    call gfx_unlock             ; ...only then may the lock drop
    call kbm_pollm              ; the keyboard mouse drags too (SPEC.md 9.6)
    call task_yield             ; background tasks stay live here
    call gfx_lock
    call si                     ; the step: where the outline is now
    call ui_drag_xor            ; redraw every pass, moved or not
    ; Linger with the outline drawn (lock held) until the next timer tick:
    ; without it the cursor blits inside gfx_unlock/gfx_lock dominate the
    ; loop and the outline is dark more often than lit.
    mov ax, [ticks]
.linger:
    call task_yield
    cmp ax, [ticks]
    je .linger
    jmp .track
.release:
    jmp ui_drag_xor             ; erase; the lock stays held to the end

ui_drag_step:                   ; outline pos = orig + (mouse - start)
    xor bx, bx                  ; BX = 0, x...
    call ui_trk_ax
    mov [ui_curx], ax
    mov bl, 2                   ; ...BX = 2, y: ui_trk_ax leaves BX alone
    call ui_trk_ax
    mov [ui_cury], ax
    ret

; ui_trk_ax - AX = ui_origx + ([mouse_x] - ui_startx), one axis of it: BX = 0
; x, BX = 2 y. A tracker step's one sum, which both steps spelled out on both
; axes (kernel size pass 10, -10). Clobbers AX and flags; BX is the index the
; caller picked, and a step may spend it (ui_track's own contract)
ui_trk_ax:
    mov ax, [mouse_x + bx]
    sub ax, [ui_startx + bx]
    add ax, [ui_origx + bx]
    ret

ui_drag:
    KFZ 26                      ; a title-bar drag
    mov si, ui_drag_step
    mov di, W_X
    call ui_track               ; ...returns with the outline erased, locked

    ; clamp x: 0 <= x and x + w <= [vid_w] (signed - x may have gone negative)
    mov ax, [ui_curx]
    mov bx, [vid_w]
    sub bx, [ui_dragw]          ; BX = rightmost legal x
    cmp ax, bx
    jle .x_high_ok
    xchg ax, bx                 ; (BX is reloaded below: 1 byte where `mov`
.x_high_ok:                     ; is 2 - the y clamp's computed bound's, 39.16.1.1)
    or ax, ax                   ; low bound last so it wins
    jns .x_low_ok
    xor ax, ax
.x_low_ok:
    mov bx, [ui_dragwin]
    call wm_snap_ax             ; back onto a multiple of 8 if this window
                                ; asked (SPEC.md 11.94). BEFORE the compare,
                                ; not after the store: what "moved" has to
                                ; mean is where the window ENDS UP, and a
                                ; drag inside one 8px step ends up nowhere
    xchg ax, [bx + W_X]         ; the new x in and the old one out...
    xor ax, [bx + W_X]          ; ...so AX = old XOR new, non-zero exactly
    xchg di, ax                 ; when it moved: DI = "the window actually
                                ; moved", where a compare, a branch and an
                                ; `inc` built a 0/1 (kernel size pass 10, -5
                                ; with the y half). Both are screen
                                ; coordinates under 0x8000, so DI stays under
                                ; it and wm_dock_snap's `inc di` cannot wrap

    ; clamp y: MBAR_H <= y and y + TITLE_H <= [vid_h] (title bar on screen)
    ; - [vid_h] the DESKTOP's, the union on an extended one (SPEC.md
    ; 39.16.1.1). It was [vid_ymax], which vid_apply derives for the PRIMARY
    ; and the union never grew, so no Below window could reach display 1.
    ; Computed here, the word and its store gone: -1 on every kernel. SI is
    ; free: KERN_BIG reloads it below, and kern_small's next read is the
    ; phase's `mov si, bx`. A bar the union's box lets into a dead zone is
    ; EXT_DEAD's to lift, title bar's last row first
    mov ax, [ui_cury]
    mov si, [vid_h]
    sub si, [bx+W_TITLEH]
    cmp ax, si
    jle .y_high_ok
    xchg ax, si                 ; (SI dead: 1 byte where `mov ax, si` is 2)
.y_high_ok:
%ifdef KERN_BIG
    mov si, MBAR_H              ; SPEC.md 39.16.2: MBAR_H is the PRIMARY's
    cmp byte [vid_ndisp], 1     ; floor, and no other card has a menu bar -
    jbe .ylow                   ; so on another display the floor is its own
    EXTCALL EXT_YLOW            ; vy, where the drag's PROPOSED x lands
.ylow:                          ; (ui_ylow, EXTD.DRV's now: SPEC.md 39.19.6)
    cmp ax, si
    jge .y_low_ok
    mov ax, si
%else
    cmp ax, MBAR_H
    jge .y_low_ok
    mov ax, MBAR_H
%endif
.y_low_ok:
    xchg ax, [bx + W_Y]         ; ...and the same for y, OR'd in. AX is dead
    xor ax, [bx + W_Y]          ; from here: nothing below reads it before
    or di, ax                   ; the reload at the union

%ifdef KERN_BIG
    EXTCALL EXT_DEAD            ; ...and the title bar has to land somewhere a
                                ; person can reach (SPEC.md 39.16.1). EXTD.DRV's
                                ; ext_e_dead (kernel size pass 14): a dead zone
                                ; is two displays, so one display is mod_gone's
                                ; CF = 1 with every register kept - nothing to
                                ; correct - once per drag, at the release
%endif
    call wm_dock_snap           ; barely over the dock? then back above it,
    jnc .nosnap                 ; if it still fits (SPEC.md 11.90)
    inc di                      ; ...and it moved after all
.nosnap:

    or di, di                   ; a click that only raised the window (above)
    jz .done                    ; leaves the screen already correct

%ifdef KERN_BIG                 ; BX IS [ui_dragwin] FROM .x_low_ok TO THE BANK
                                ; BELOW: wm_snap_ax, EXT_YLOW's arm,
                                ; ui_drag_dead, wm_dock_snap, EXT_LAND's
                                ; (ui_drag_size), ui_drag_phase and wm_dc_take
                                ; all preserve it, so the four reloads it had
                                ; went (kernel size pass 9)
    EXTCALL EXT_LAND            ; THE SIZE THIS WINDOW WANTS, BEFORE ANY OF THE
                                ; CLAMPS BELOW SEE IT (SPEC.md 11.100.3/11.100.4)
    cmc                         ; EXTD.DRV answers CF = 1 NOT moved, so
                                ; mod_gone - no image, one display - reads as
                                ; "not moved" here (SPEC.md 39.19.6)
                                ; - CF = 1 if the size moved, which the drag
                                ; cache may not survive. Read by the `jc`
                                ; below and by nothing after it, so it is not
                                ; banked across the cache (kernel size pass
                                ; 16: the pushf/popf pair round it was dead,
                                ; -2 - everything from the bank down sets its
                                ; own flags before it reads one).
                                ;
                                ; KERN_BIG ONLY, and that is not a saving so
                                ; much as an observation: nothing in a drag can
                                ; change a SIZE on a machine with one display -
                                ; wm_strad_fit returns at its first compare,
                                ; wm_dock_snap moves y and ui_drag_phase moves
                                ; x - so 11.100.3 is a no-op there by
                                ; construction and 11.100.4 has nowhere to land
%endif
%ifndef NODRAGCACHE
%ifdef KERN_BIG
    jc .nocache                 ; a drag that RESIZES is not a drag the cache
                                ; can replay: its relabel moves the banked
                                ; rect's origin and leaves the extents alone,
                                ; "because a drag does not resize" (SPEC.md
                                ; 11.96.12). wm_su_ck would refuse the buffer
                                ; anyway; this saves taking it
    test byte [bx + W_FLAGS + 1], WF_DESK >> 8
    jnz .nocache                ; ...nor is a DESK window's (SPEC.md 11.103.6):
                                ; banked off the glass it holds whatever covers
                                ; it, and wm_draw_win's desk arm never replays
%endif
    ; ui_drag_phase, WRITTEN HERE (kernel size pass 17): the drop's x onto
    ; the phase the drag cache can replay, below.
    mov si, bx
    mov cx, [si + W_X]          ; the drop as the clamps left it, banked - x
                                ; ALONE, because x alone is what moves below
    mov ax, cx
    sub ax, [ui_origx]          ; AX = dx, signed, and SF its sign...
    jns .ph8                    ; ...truncated TOWARD ZERO to a multiple of
    add ax, 7                   ; 8. The sign is the whole of it: `and ax,
.ph8:                           ; -8` alone rounds toward MINUS INFINITY, so
    and ax, -8                  ; on a leftward drag it would move the window
                                ; further from the origin - out of the
                                ; interval the safety argument above rests on
                                ; - and a negative delta biased by 7 first
                                ; rounds toward zero instead. It was
                                ; ui_drag_ph8, a negate-mask-negate routine
                                ; with this one caller (kernel size pass 10,
                                ; -11)
    add ax, [ui_origx]
    mov [si + W_X], ax          ; W_Y IS LEFT ALONE (SPEC.md 11.96.13.1): the
                                ; drop lands on the row the hand chose
%ifdef KERN_BIG                 ; kern_small has one display and no
                                ; vid_disp_find (SPEC.md 39.12)
    EXTCALL EXT_PHASE           ; ONE DISPLAY: the interval argument above is
                                ; the whole proof and nothing more is asked -
                                ; mod_gone, every register kept. (AX IS the
                                ; W_X just stored, CX the bank, SI the window.)
                                ; TWO: EXTD.DRV's ext_e_phase since kernel size
                                ; pass 14 - the legal top-lefts are a UNION of
                                ; two rectangles and not an interval, so a phase
                                ; along EITHER axis can leave the origin in the
                                ; dead zone - x moves toward ui_origx while y
                                ; holds the row the drop chose, and that pair
                                ; need not be a point any card has. ui_drag_dead
                                ; ran before this and cannot see it, and nothing
                                ; after it moves the origin back. So the phased
                                ; point is asked the same question and a NO
                                ; undoes the phase: the drop stands where the
                                ; clamps left it and replays by cards, the
                                ; one-time-in-eight cost this exists to avoid,
                                ; paid only on the seam. vid_disp_find preserves
                                ; CX, which is why the bank survives the call
%endif
                                ; ...onto a multiple of 8 FIRST (SPEC.md
                                ; 11.96.13): the cache can only replay the
                                ; pixels at a dx whose low three bits are 0,
                                ; and a hand drops a window on an arbitrary
                                ; one - so seven drags in eight were refused
                                ; and redrew in full. This is where that is
                                ; paid, in up to 7px of HORIZONTAL drop
                                ; precision - and in x alone: dy is deliberately
                                ; not snapped (SPEC.md 11.96.13.1)
    call wm_dc_take             ; THE DRAG CACHE (SPEC.md 11.96.12): bank the
                                ; content while it is still on the glass at the
                                ; old place, so wm_draw_win below replays it at
                                ; the new one instead of ordering a W_PAINT.
                                ; HERE and not after the move: two lines down
                                ; wm_paint_dmg paints the desktop over exactly
                                ; the pixels this is saving
.nocache:
%endif

                                ; A DRAG IS ALLOWED TO CROSS THE SEAM (SPEC.md
%ifdef KERN_BIG                 ; 39.16.1) and ui_drag_size above is what it
    mov ax, [bx + W_X]          ; costs when it does - ONE bank now, where this
    mov [bx + W_NATR + NR_X], ax    ; site used to run a second clamp of its
    mov ax, [bx + W_Y]          ; own. It was wm_nat_bank_xy, this site's
    mov [bx + W_NATR + NR_Y], ax    ; alone: the POSITION copied and the size
                                ; left as banked, with AX and the flags dead
                                ; here (kernel size pass 16, -7)
%else
    call wm_nat_bank            ; (docs/plans/completed/WINDOW-SIZING-PLAN.md 12.1: three
%endif                          ; mechanisms shared this job and each had its
                                ; own defect).
                                ; The bank is POSITION ONLY where a size can
                                ; move and the whole rect where it cannot
                                ; where the user put it is where it goes back to
                                ; when the adapter changes (SPEC.md 39.11.2.1)
                                ; - POSITION ONLY, because the two clamps above
                                ; are clamps and the bank exists precisely so a
                                ; clamp cannot become its own source (11.100.3).
                                ; Banking the straddle cut is what made a window
                                ; walked across the seam and home again come
                                ; back 60 rows shorter for the rest of the
                                ; session.
                                ;
                                ; And BELOW ui_drag_phase, not above it: that
                                ; snap moves x by up to 7px (SPEC.md 11.96.13)
                                ; and it is the LAST thing to touch the rect, so
                                ; banking first records a rect the record does
                                ; not hold and the window shifts by that much on
                                ; the next adapter change. The two arrived from
                                ; different branches and the merge of them
                                ; assembled perfectly with the bank in the wrong
                                ; place, which is what a merge is for catching

    mov si, bx                  ; SI = the window: BX still is, here
%ifndef REDRAWFULL
    mov ax, [ui_origx]          ; ...AND WHAT THE DROP IS ABOUT TO LAND ON
    mov bx, [ui_origy]          ; (SPEC.md 11.96.16.2): banked here, judged
    mov cx, [ui_dragw]          ; against the glass, which still shows this
    mov dx, [ui_dragh]          ; window where it was. wm_rz_paint is the
                                ; funnel for every GEOMETRY change and a drag
    call wm_dg_precover         ; is not one of them
%endif

    ; It moved. Only two rects changed: the one it left and the one it now
    ; occupies - everything outside their union is still correct on screen,
    ; so this is wm_paint_dmg's case, not wm_paint_all's (SPEC.md 11.91). The
    ; union rather than two passes because the two overlap on any short drag,
    ; and a rect that big is still a fraction of the screen.
    mov ax, [ui_origx]          ; where it was, drop shadow included
    mov cx, ax
    add cx, [ui_dragw]
    mov bx, [ui_origy]
    mov dx, bx
    add dx, [ui_dragh]
    mov si, [ui_dragwin]        ; ...AGAIN: wm_dg_precover spends SI, AX,
                                ; BX and CX (its banner; tests/dockmark.py
                                ; went red on a straddle without this reload)
    call wm_dmg_vacate          ; WHERE IT WAS is the whole of what can have
                                ; gone stale (SPEC.md 11.91.2) - recorded
                                ; BEFORE the union below grows AX..DX past it.
                                ; It is what makes dragging a window ACROSS
                                ; another one cost the other one nothing
    call wm_dmg_union           ; ...grown to cover where it is now
%ifdef KERN_BIG
    mov byte [wm_dmg_npro], 1   ; A DRAG PROMOTES NOBODY (SPEC.md 11.103.6): it
%endif                          ; never changes which window is front. An
                                ; ordinary window was raised before its title
                                ; drag and is the moved window the marking
                                ; pass always redraws, so .promote had nothing
                                ; to do; a WIDGET's front application window
                                ; lies clear of the damage and was re-titled
                                ; on every drop - the 15-call path
    call wm_paint_dmg           ; caller-held lock, per the wm contract
%ifndef NODRAGCACHE
    call wm_dc_done             ; ...and the waiver is spent (SPEC.md 11.96.12)
%endif
.done:
    jmp gfx_unlock              ; NO second gfx_lock here - already held (§7)

; (ui_drag_size: EXTD.DRV's EXT_LAND, kernel/extmod.inc - SPEC.md 39.19.6)

; -----------------------------------------------------------------------------
; ui_drag_phase - put a dropped window's x where the drag cache can replay it
;                 (SPEC.md 11.96.13). x ONLY - see the dy paragraph below
; in:  BX = the window, its W_X already clamped and snapped; ui_origx = the old
;      one (ui_origy is read by the caller, not by this)
; out: nothing; preserves every register
;
; 11.96.12's byte phase is not a bug and cannot be argued away: gfx_save lays
; the buffer out from x1 rounded DOWN to a framebuffer byte, so the pixels can
; be replayed at another x only where the content sits at the same offset
; inside its byte. What was wrong was leaving that to CHANCE - a mouse drops a
; window on an arbitrary pixel, so dx & 7 was 0 one time in eight and the other
; seven redrew the window card by card. Measured on 5150/Hercules, Solitaire:
; 210 calls at dx = -64 against 1,007 at dx = -60.
;
; So the drop is moved onto the phase instead, and the direction is the whole
; safety argument: it always moves TOWARD the origin, never away. The window was
; legal where it started and legal where the clamps left it, the legal x's are
; an INTERVAL, so every point between the two is legal as well - which is why
; this needs no clamp of its own and cannot fight wm_dock_snap, ui_drag_dead or
; the dual-display bounds above. Rounding to the NEAREST multiple would be
; half the error and is not worth re-deriving those bounds here.
;
; dy IS NOT DONE HERE, AND THE ONE-LINE VERSION THAT DID IT IS GONE ON PURPOSE
; (SPEC.md 11.96.13.1). There is no LAYOUT reason to: rows are whole, so any dy
; replays correctly as far as gfx_save's buffer is concerned. There IS a DITHER
; reason, and it is real - gfx_fill_gray is "(x + y) even = white, odd = black",
; phased on ABSOLUTE screen coordinates so that wm_dmg_gray can draw the desktop
; as fragments and get the pixels drawing it whole would give, and files.inc
; draws a Disk window's scroll-bar track with it, fdlg.inc the file dialog's,
; and the Task Manager its whole memory map with gfx_fill_pat, which is
; screen-aligned on y & 7. Replay any of that an ODD number of rows away and
; every dithered pixel comes back inverted, and it persists, because wm_dc_done
; keeps the cache as an ordinary raise cache.
;
; Snapping dy fixed that and cost more than it bought. dx's 7px never reaches
; the user - 11.94 has already put W_X on the phase, so dx is a multiple of 8 by
; construction and the snap moves nothing - and NOTHING does that for y, so the
; y snap was 7px of drop precision on every window on every adapter, and a
; sub-8px nudge that moved the window not at all. What it bought is a 50%
; checkerboard in the opposite phase, inside the solid chrome of a scroll-bar
; track, with no adjacent dither to seam against: visible to a pixel diff and
; not to a reader. So the residue is ACCEPTED and named - tests/dispcorner.py
; classifies it as an inverted checkerboard rather than tolerating a count, and
; anything that is NOT one still fails the run.
;
; The safety argument would have carried over word for word (the legal y's are
; an interval too, MBAR_H at the top and wm_dock_snap's ceiling at the bottom),
; which is why this was easy to ship and why the withdrawal is an argument about
; COST rather than a bug report. It still runs AFTER ui_drag_dead and
; wm_dock_snap - it is the last thing to touch the rect before wm_dc_take banks
; it - so a window driven into a clamp now lands exactly ON it again.
;
; THE TWO-DISPLAY GUARD BELOW SURVIVED THE WITHDRAWAL, and it is the half of
; 11.96.13.1 that is a bug report rather than a cost argument. The interval
; argument holds on ONE display and fails on two: the legal top-lefts are a
; UNION of two rectangles, so a phase along either axis can land the origin in
; the dead zone - here x walks back toward ui_origx while y holds the row the
; hand chose, and that pair need not be a point any card has. Withdrawing the
; dy snap narrowed it (a snapped window's dx is already a multiple of 8, so the
; phase moves nothing) without closing it: WF_NOSNAP windows still move up to
; 7px in x. ui_drag_dead ran before this and cannot see it; wm_strad_fit and
; wm_su_vset run after it and neither moves an origin. So the phased point is
; asked vid_disp_find's question and a NO undoes the phase.
;
; It is inside the caller's %ifndef NODRAGCACHE, and so is the body below, so a
; DRAGCACHE=0 reference build drops the window exactly where it always did AND
; carries not one byte of this - the A/B stays honest in both.
; -----------------------------------------------------------------------------
%ifndef NODRAGCACHE
; (ui_drag_phase is not a routine since kernel size pass 17: its body is
; written at ui_drag's one call, where kent_di's bank and the call go, -9.
; ui_drag holds only BX across it, which it never writes)

%endif

; -----------------------------------------------------------------------------
; ui_drag_xor - draw (or erase - XOR is its own inverse) the drag outline at
;               the current tracked position
; in:  [ui_curx]/[ui_cury] top-left, [ui_dragw]/[ui_dragh] size
; out: nothing
; clobbers: AX, BX, CX, DX
; -----------------------------------------------------------------------------
ui_drag_xor:
    call rect_get               ; AX = x1, BX = y1, CX = w, DX = h: the four
    dw ui_curx                  ; words are adjacent (the %if under the .bss)
    add cx, ax                  ; - wm.inc's loader where four loads were 15
    dec cx                      ; bytes (kernel size pass 21, -10; ~+99 cycles
    add dx, bx                  ; a draw, twice a tick-long drag pass: under
    dec dx                      ; 0.1% of it). x2 = x1 + w - 1, y2 likewise
    jmp vga_xor_rect_vram       ; clips, so off-screen edges are fine.
                                ; VRAM-direct (SPEC.md 32): the outline is a
                                ; transient overlay like the cursor - it is
                                ; always XOR-erased before the lock drops, so
                                ; the overlay is always erased before
                                ; anyone else can draw.
                                ; A TAIL CALL, both ends `.text`

; -----------------------------------------------------------------------------
; ui_grow - grow-box resize: XOR outline anchored at the window's top-left,
;           its SIZE follows the mouse; W_W/W_H commit on release
;           (SPEC.md 11.1/13 - ui_drag's binding lock/XOR ordering, verbatim)
; in:  BX = window ptr (frontmost, WF_SIZABLE), CX = mousedown x, DX = " y
; out: nothing; W_W/W_H updated (clamped WMIN_W/H .. screen edge), and the
;      union of the old and new rects repainted
; clobbers: AX, BX, CX, DX, DI (internal helper of the UI task)
;
; Reuses ui_drag's statics - one tracker runs at a time on the single UI
; task: ui_curx/ui_cury hold the FIXED outline origin (W_X/W_Y),
; (ui_drag_dead is EXTD.DRV's ext_e_dead since kernel size pass 14: a dead
; zone needs two displays, and two displays need the image - SPEC.md 39.19.6)

; ui_origx/ui_origy the frame size at mousedown, ui_dragw/ui_dragh the
; tracked size ui_drag_xor draws. The low clamp applies every pass (the
; XOR rect must stay well-formed); the screen-edge clamp applies at
; release. The gfx lock is only ever released while the outline is erased,
; and the release path never re-takes the held lock (SPEC.md 7/13).
; -----------------------------------------------------------------------------
ui_grow_step:
    xor bx, bx                  ; tracked size = orig + (mouse - start),
    call ui_trk_ax              ; clamped low so the XOR rect stays
                                ; well-formed
    cmp ax, WMIN_W
    jge .wok
    mov ax, WMIN_W
.wok:
%ifndef NOSIZESNAP
                                ; THE OUTLINE SNAPS TOO (SPEC.md 11.94.5), so
    mov bx, [ui_dragwin]        ; the frame that lands is the frame the hand
    call wm_snap_w              ; let go of - the release below already ends in
                                ; wm_snap_win, so without this the window would
%endif                          ; jump up to 7px inside the rectangle on the
    mov [ui_dragw], ax          ; glass. The grow box then steps 8px across
    mov bx, 2                   ; (BX may be [ui_dragwin] here: a whole store)
    call ui_trk_ax
    cmp ax, WMIN_H
    jge .hok
    mov ax, WMIN_H
.hok:
    mov [ui_dragh], ax
    ret

ui_grow:
    mov si, ui_grow_step
    mov di, W_W
    call ui_track               ; ...returns with the outline erased, locked
    mov bx, [ui_dragwin]

    ; Where it WAS is the whole of what a resize can have uncovered (SPEC.md
    ; 11.91.2), and the origin is the one banked at mousedown - fixed for the
    ; whole grow, even though wm_dock_snap may move it below. A window that
    ; only GREW uncovers nothing at all, so its neighbours cost nothing.
    push bx                     ; BX alone: AX, CX, DX and SI are all
    mov si, bx                  ; loaded fresh below before they are read
    call rect_get               ; AX/BX = the size at mousedown (ui_origx/y),
    dw ui_origx                 ; CX/DX = the fixed origin (ui_curx/y): four
    xchg ax, cx                 ; adjacent words, once per grow (kernel size
    xchg bx, dx                 ; pass 21, -7 against six loads and adds)
    add cx, ax                  ; x2 = x + w: the drop shadow's own column
    add dx, bx
    call wm_dmg_vacate
    pop bx

    ; clamp w, then h: this window's own minimum <= size <= [vid_w] - W_X
    ; (high bound first, low wins - and the low one is wm_min_ax's now,
    ; SPEC.md 11.100.2, which answers WMIN_W/WMIN_H for a window that
    ; declared nothing). ONE BODY, ui_grow_clamp below, indexed by DI: the
    ; two axes were the same twenty-odd bytes written twice (kernel size
    ; pass 10, -18). DI is dead here - ui_track spent it and the bank below
    ; reloads it.
    xor di, di                  ; DI = 0, the width...
    call ui_grow_clamp
    push cx                     ; the width is settled and CX is the only
    inc di                      ; register free to hold it across the call
    inc di                      ; ...DI = 2, the height: ui_grow_clamp and
    call ui_grow_clamp          ; wm_min_axd keep DI (kernel size pass 18, -1)
    mov dx, cx
    pop cx

%ifndef NOSIZESNAP
    mov ax, cx                  ; ...AND SNAPPED BEFORE THE ASK, not after it
    call wm_snap_w              ; (SPEC.md 11.94.5): the two clamps above can
    mov cx, ax                  ; each move an already-snapped outline off the
%endif                          ; grid, and offering the window a width the
                                ; kernel is about to take 7px off is not a
                                ; negotiation. wm_snap_win below stays the
                                ; backstop for one that answers with its own
    mov di, ui_rzx              ; SPEC.md 11.90.3: the rect BEFORE it changes,
    call wm_bank4               ; because the repaint at the bottom has to tell
                                ; a pure SHRINK from anything else - and the
                                ; record is rewritten between here and there by
                                ; wm_dock_snap, wm_land_fit and wm_snap_win,
                                ; any of which can move the origin. W_X..W_H
                                ; into ui_rzx..ui_rzh, four words (the %if
                                ; under the .bss), through wm.inc's banker,
                                ; which keeps CX and SI (kernel size pass 15:
                                ; -10, for the call and its pushes)
    call wm_ask_size            ; the window gets a say BEFORE the record
    mov [bx + W_W], cx          ; changes (SPEC.md 11.1): it answers with the
    mov [bx + W_H], dx          ; size it will take, per axis, and by then
                                ; nothing has been drawn at the other one

    ; A grow that stopped just over the dock is nudged back above it, if it
    ; still fits there (SPEC.md 11.90). It moves the ORIGIN, which nothing
    ; else in this loop does, so the old bottom is banked first: the union
    ; below has to reach it whichever way the origin went.
    mov ax, [bx + W_Y]
    add ax, [ui_origy]          ; the old rect's last row, origin unmoved
    call wm_dock_snap           ; (all registers preserved)
    call wm_usr_mark            ; A USER SIZED IT, so no preference may put a
                                ; different size back (SPEC.md 11.100.5) - and
                                ; BEFORE the fit below, not after it: a grow
                                ; that crosses the seam changes the adapter
                                ; kind, and an unmarked window would be handed
                                ; its published size instead of the one the
                                ; hand just dragged out
%ifdef KERN_BIG
    call wm_nat_bank            ; ...AND NEITHER MAY THE BANK (SPEC.md
                                ; 39.16.3.5). wm_usr_mark closes the PREFERENCE
                                ; half of 11.100.5 - wm_pref_take reads wm_usrsz
                                ; and declines - and wm_strad_fit opens with
                                ; wm_nat_take_wh, which consults no mark at all.
                                ; The bank is not written until below, so a grow
                                ; across the seam was handed the PRE-GROW size
                                ; and the whole resize was discarded: the
                                ; outline tracked to 946x136 and the record came
                                ; back 266x180. Banked HERE, where the take
                                ; reads it, that take is a no-op and the clamp
                                ; still bounds the answer
    EXTCALL EXT_LAND            ; a grow can push a frame across the seam too
%endif                          ; (SPEC.md 39.16.3)
    call wm_snap_win            ; ...and the ALIGNED x is a question about the
                                ; WIDTH now (SPEC.md 11.95.2): a window shrunk
                                ; off the screen's right edge stops being flush,
                                ; so column 0 stops being an aligned content
                                ; origin and 7 is the leftmost one again. Last,
                                ; after both fits, for wm_fit's reason - the
                                ; snap moves left and only stays legal once the
                                ; right edge has been dealt with
    call wm_nat_bank            ; the size the user chose, banked AFTER the snap
                                ; because the snap may have moved the origin,
                                ; and after the straddle fit for its reason
                                ; (SPEC.md 39.11.2.1)
                                ;
                                ; LEFT EXACTLY AS IT WAS, and the bank above is
                                ; an ADDITION rather than a move. Making this
                                ; one xy-only is arguable on 11.100.3 - banking
                                ; behind a clamp banks the cut, which is why
                                ; ui_drag's release uses wm_nat_bank_xy here -
                                ; but it is not needed to fix anything: on a
                                ; SINGLE display wm_land_fit returns at its
                                ; first compare, so the reorder's only effect
                                ; there is the banked size becoming the PRE-snap
                                ; one, a change to every machine for a rule
                                ; about the seam. The added bank leaves the
                                ; final banked state identical on such a
                                ; machine; reordering this one does not

    ; --- A PURE SHRINK OWES ITS CONTENT NOTHING (SPEC.md 11.90.3) ----------
    ; Every pixel inside the new content rect is still what the application
    ; drew: wm_dmg_gray clips the dither to the windows about to cover it and
    ; wm_draw_win writes the frame whole. Armed HERE, while BX is still the
    ; window and before the union arithmetic below spends it; AX is the old
    ; last row and that comparison is still to come.
    push ax
    xor ax, ax                  ; (AX is banked and reloaded next: a 3-byte
    mov [wm_dmg_rzwin], ax      ; accumulator store, kernel size pass 18, -1)
    mov ax, [bx + W_X]
    cmp ax, [ui_rzx]
    jne .norz                   ; the origin moved: the content went with it
    mov ax, [bx + W_Y]
    cmp ax, [ui_rzy]
    jne .norz
    mov ax, [bx + W_W]
    sub ax, [ui_rzw]            ; `sub` sets the flags `cmp` would, and keeps
    ja .norz                    ; the difference: wider means the new columns
    mov cx, ax                  ; were never drawn, and ZERO means this axis
    mov ax, [bx + W_H]          ; did not move at all. CX is dead here - the
    sub ax, [ui_rzh]            ; union below reloads it
    ja .norz
    or cx, ax                   ; ...AND A RESIZE THAT CHANGED NOTHING VACATES
    jz .nodmg                   ; NOTHING (SPEC.md 11.91.5): all four words as
                                ; [ui_rz*] banked them, so the release uncovered
                                ; no ground and drew nothing new and there is no
                                ; damage rect to paint at all. Judged HERE and
                                ; not off the size wm_ask_size answered, because
                                ; wm_dock_snap, wm_land_fit and wm_snap_win each
                                ; move the ORIGIN while the size stands still -
                                ; and every one of those DOES vacate ground
    mov [wm_dmg_rzwin], bx
.norz:
    pop ax

    ; Only the rect it had and the rect it has changed, so the repaint is
    ; their union: wm_paint_dmg's case, not wm_paint_all's (SPEC.md 11.91).
    ; Dragging a corner used to repaint every window on the screen.
    mov dx, [bx + W_Y]
    add dx, [bx + W_H]          ; the new last row...
    cmp dx, ax
    jae .uh
    mov dx, ax                  ; ...or the old one, whichever is lower
.uh:
    ; x is the union of BOTH rects, and it did not used to have to be: a width
    ; change never moved this origin until wm_snap_win above started answering
    ; a different x once the window stops spanning the screen (SPEC.md
    ; 11.95.2). Taking the new rect alone leaves the seven columns the window
    ; VACATED standing on the desktop. With the origin unmoved this is the
    ; larger of the two widths off the one x, exactly as before.
    mov ax, [bx + W_X]          ; new x2 = x + w, the drop shadow's own
    mov cx, ax                  ; column...
    add cx, [bx + W_W]
    mov di, [ui_curx]           ; (DI is dead here: ui_grow's callers own none)
    cmp ax, di                  ; x1 = the leftmost of the two
    jbe .ux
    mov ax, di
.ux:
    add di, [ui_origx]          ; ...against old x2 = old x + old w, the larger
    cmp cx, di                  ; kept (kernel size pass 15: each origin loaded
    jae .uw                     ; once, -4)
    mov cx, di
.uw:
    mov bx, [bx + W_Y]          ; (the read completes before BX changes)
    call wm_paint_dmg           ; caller-held lock, per the wm contract
    and word [wm_dmg_rzwin], 0  ; a one-shot, and its life is that one call
    jmp gfx_unlock              ; NO second gfx_lock here - already held (§7).
                                ; (`and`, -1: gfx_unlock's first act on every
                                ; kernel is a compare, so no flag left here is
                                ; read - kernel size pass 18)

.nodmg:                         ; nothing moved and nothing changed size, so
    pop ax                      ; no window owes a pixel - this one included,
                                ; which wm_dmg_wins would have marked by
                                ; POINTER whatever the rect said (11.91.2).
                                ; The AX the rz block pushed is still owed
    and word [wm_dmg_stwin], 0  ; ...and the vacated rect is a one-shot whose
                                ; keeper is wm_dmg_wins, which this path is the
                                ; first to arm and never reach: left set it
                                ; would describe a window to the NEXT damage
                                ; rect in the system. [wm_dmg_rzwin] needs no
                                ; clearing - the block above zeroes it first
                                ; and this arm never set it
    jmp gfx_unlock

; -----------------------------------------------------------------------------
; ui_grow_clamp - one axis of ui_grow's release clamp
; in:  BX = the window, DI = 0 the width or 2 the height (a word index: the
;      dragged size, the screen's extent and the window's origin are each a
;      word pair in that order - asserted below)
; out: CX = the size, within wm_min_axd's floor and the screen edge
; clobbers: AX, DX, flags (the pairs' layout is asserted under the .bss)
; -----------------------------------------------------------------------------
ui_grow_clamp:
    mov ax, [ui_dragw + di]
    mov dx, [vid_w + di]
    sub dx, [bx + di + W_X]     ; DX = the cap: the screen edge less the origin
    cmp ax, dx
    jle .high_ok
    mov ax, dx
.high_ok:
    mov cx, ax                  ; the clamped size, banked while AX carries
    mov ax, dx                  ; the CAP into wm_min_axd...
    mov dx, di                  ; ...and DL selects the axis: 0 width, non-0
    call wm_min_axd             ; height - or WMIN_W/WMIN_H, which is what
    cmp cx, ax                  ; this always was
    jge .low_ok
    mov cx, ax
.low_ok:
    ret

; -----------------------------------------------------------------------------
; ui_dispatch - route one menu selection (SPEC.md 13)
; in:  AX from menu_track: 0xFFFF = nothing selected, else AH = bar cell
;      index (0 = the System menu), AL = item index
; out: nothing (CMD_REBOOT never returns)
; clobbers: AX, BX, CX, DX, SI, DI, BP (internal helper of the UI task; BP
;           is the handler .app bills, and ui_cmd's .close lcall)
;
; Three routes, in this order (SPEC.md 12/12.2/12.3):
;   AH = 0                  the System menu - identical in every
;                           application; cmd = CMD_ABOUT + item
;   AM_ONCMD = 0            a kernel-dispatched set, i.e. Locator;
;                           cmd = CMD_CLOSE + item (cell 1, File)
;   otherwise               the active application's own handler, called
;                           exactly like W_ONCLICK: under the gfx lock, on
;                           this task, billed to the owning instance
; -----------------------------------------------------------------------------

; -----------------------------------------------------------------------------
; ui_loc_gate - point Locator's conditional items at their live or disabled
;               string, just before a menu can be dropped (SPEC.md 47 rule 5)
; in:  nothing
; out: nothing; clobbers AX, BX and the flags - and NOTHING ELSE: its one
;      caller is ui_task's press arm holding x and y in CX/DX for menu_track,
;      which writes AX and BX before it reads them, as fm_bar_gate_x and
;      ui_dispatch do (kernel size pass 18: the AX/BX bank was -4)
;
; 'Close Window' with nothing open used to be a live item that answered with a
; beep. Whether a window is there is a stable, cheap fact - `wm_top` - so it is
; exactly what rule 5 says to grey rather than refuse, and it is the case a
; user meets on the desktop at boot before meeting any other.
;
; The swap is a store into the item ARRAY, which is the same idiom a package
; uses (SPEC.md 12.2: point AMENU_ITEMS at a different string). It runs on the
; press that opens the bar rather than at layout time because nothing relays
; the bar out when the last window closes - `menu_check` hands ownership over,
; but Locator's own item list is static and would keep whatever it last held.
;
; NOT called before a popup (§12.4) or from menu_relayout: this list is only
; ever read while a menu is dropping, and one call site is one thing to keep
; right. Launches refused at a kind's cap (ui_cmd's beep, SPEC.md 29.4.1)
; stay beeps rather than greying, because the predicate is per-kind rather than
; one word - and they ARE beeps now, which is a correction to what this
; paragraph used to assert. app_launch fronted an existing instance at ANY cap
; and answered CF=0, so a multi-instance kind at its cap did nothing, said
; nothing and made nothing (SPEC.md 29.4.1). Nobody could see it until the slot
; classes gave the machine enough workers to reach a cap of ten at all: on six
; slices the seventh Bounce failed on the TASK table, which really did beep.
; Disk is not in the list - fm_choose counts FM_MAXWIN itself (§22.1).
; -----------------------------------------------------------------------------
ui_loc_gate:
    mov ax, menu_s_close        ; live: the plain string
    call wm_top                 ; BX = frontmost visible, 0 = nothing to close
    or bx, bx
    jnz .set
    dec ax                      ; ...or its MENU_DIS twin, the byte before it
.set:
    mov [menu_items_file], ax   ; Close Window is item 0 now: Locator's File
                                ; menu is that item and nothing else, the
                                ; builtins having moved to Builtins (12.3.1)
                                ; (item 1, Remove Shortcut, is desk_select's:
                                ; it changes when the selection does)
%ifdef KERN_BIG
    call COLD_SEG:hb_ok_x       ; ...and Hibernate greys with its reason
                                ; (SPEC.md 87.2): no fixed disk, or extended
                                ; memory held that the image would not carry.
                                ; The CHOICE is hb_ok_x's own tail now - it is
                                ; the only reader its answer ever had, and the
                                ; three movs are .cold bytes there
%endif
    ret

ui_dispatch:
    inc ax                      ; 0xFFFF, nothing selected? A byte under
    jz .ret                     ; `cmp ax, 0xFFFF`, and `or ah, ah` below
    dec ax                      ; sets the flags afresh
    or ah, ah
    jz .kernel                  ; cell 0: the System menu
    xor dx, dx                  ; DL = WHICH HANDLER: 0 the set's AM_ONCMD,
                                ; 1 the About handler, 2 the kernel's Close.
                                ; A register and not the .bss word it was:
                                ; nothing between here and its one reader
                                ; below touches DX (gfx_lock and wm_strseg
                                ; preserve it), and the three .app tails are
                                ; one guard now (kernel size pass 9)
    mov bx, [menu_abcell]       ; the app-NAME cell (SPEC.md 12.7)? It is
    or bx, bx                   ; APPENDED after the app's own menus, so it
    jz .notab                   ; is tested before the set - and it is legal
    cmp bl, ah                  ; on a window that has no menu set at all,
    jne .notab                  ; which the test below would have dropped
    inc dx                      ; DL = 1, the About handler...
    cmp al, [menu_abclose]      ; ...unless it is the bottom item, Close, and
    jne .app                    ; that one is the KERNEL's whatever the
    inc dx                      ; application is: DL = 2 answers it here
    jmp short .app              ; rather than handing it on, so no package
                                ; ever sees an item it was not written for
                                ; (SPEC.md 12.7)
.notab:
    mov bx, [menu_set]
    or bx, bx
    jz .ret                     ; a window with no menus cannot be here
    push es                     ; the set is the OWNER's data (SPEC.md 12.2):
    push ds                     ; Locator's lives in kernel .text, a
    pop es                      ; package's in its own segment - so this
    mov di, [menu_win]          ; read must go through the owner's segment,
    or di, di                   ; like every other read of the set. Through
    jz .ownset                  ; DS it tested a random word of kernel .text
    call wm_strseg              ; at the package set's offset, and dispatched
.ownset:                        ; app menus as Locator commands whenever that
    cmp word [es:bx + AM_ONCMD], 0  ; word happened to be zero. (Locator's ES
                                ; is DS, the kernel's - [menu_set] was just
                                ; read through it - which is KES's value:
                                ; kernel size pass 22, -3 on kern_mega)
    pop es
    jne .app
.kernel:
    cmp ah, 1                   ; cmd = the cell's base + the item index, for
    ja .ret                     ; the two kernel-dispatched cells (SPEC.md
    jb .sys                     ; 14.6); a set with more cells must have had
    add al, CMD_CLOSE - CMD_ABOUT ; a handler. Locator's File is CMD_CLOSE's,
.sys:                           ; the System menu CMD_ABOUT's - the base as
    cbw                         ; arithmetic, where it was a two-word table
    inc ax                      ; and its index (kernel size pass 20, -9).
    jmp ui_cmd                  ; AH = 0: AL is an item index, below the 16 a
                                ; popup holds, and CMD_ABOUT is the `inc`
.ret:
    ret

.app:
    ; The menu handler is a window callback reached through the bar, so it
    ; gets the W_ONCLICK treatment verbatim (SPEC.md 12.2): gfx lock, the
    ; owning instance stamped for sound grants (SPEC.md 34.3) and billed
    ; for the cycles it spends (SPEC.md 8.1). The selection STAYS IN AX:
    ; it parked in .bss (ui_menusel) while task_cycles, which answers in
    ; DX:AX, was called here - it is ui_bill's now, and ui_bill banks AX
    ; round it. Nothing below writes AX: gfx_lock's clobber is the flags,
    ; and wm_strseg's KES is push cs / pop es (kernel size pass 18: the
    ; store, the reload and the word, -6 .text -2 .bss)
    dec ah                      ; cell -> the app's own 0-based menu index
    call gfx_lock
    mov bx, [menu_win]          ; the lock dropped between menu_track and
    or bx, bx                   ; here, so re-check the owner before calling
    jz .app_done                ; into it. This guard used to be unreachable
    test byte [bx + W_FLAGS], 2 ; insurance once - the old reasoning was
    jz .app_done                ; "only packages reach this path, and
                                ; packages had no tasks then", false twice
                                ; over now. Locator's fm_menus made it
                                ; LOAD-BEARING (SPEC.md 12.3): a kernel
                                ; window can be destroyed by a command
                                ; picked from its own bar while the lock
                                ; was down - and a package's own worker
                                ; (SPEC.md 20.6) could tear its window down
                                ; from inst_task_die in that same gap (until
                                ; BR-4 posted that teardown to this task).
                                ; wm_destroy clears the bit under the lock
                                ; we hold, and only the UI task (us) calls
                                ; wm_create, so the slot cannot be recycled
                                ; behind this test.
    cmp dl, 1
    jbe .handler
    ; 'Close' from the app-name menu (SPEC.md 12.7): the close box of
    ; SPEC.md 13 reached from the bar, and the same routine answers both.
    ; It runs inline rather than through ui_post_cmd because ui_dispatch is
    ; reached with NO lock held - menu_track's was released before the call -
    ; which is exactly why the close box's release (.mup) takes its own lock
    ; too. The guard above is the one it always made, for the same reasons.
    call app_close_win          ; in: BX; lock held, UI task (SPEC.md 29.4).
                                ; Unbilled, like the close box - and here it
                                ; could not be billed anyway: the record the
                                ; cycles would go to is the one being freed
    jmp short .app_done
.handler:
    mov si, bx                  ; the handler's contract: AL = item,
                                ; AH = menu, SI = window, BX = the set
    mov bp, WC_ABOUT            ; the About handler the window's class
    call wm_hnd                 ; names (SPEC.md 11.104), read off [menu_win]
    mov cx, bp                  ; (gfx_lock preserves BX; BP is spent below)
    mov bx, [menu_set]
    or dl, dl                   ; ahead of the test, which only decides
    jnz .cbok                   ; whether the name cell's is the one called -
                                ; not AM_ONCMD. It was wm_about_get, a
                                ; one-instruction routine (kernel size pass
                                ; 16, -7 here). BX may be 0 here (no menu
                                ; set), so the set is never read on that arm
.oncmd:
    push es                     ; the set is the OWNER's data (SPEC.md 12.2),
    mov di, si                  ; so AM_ONCMD is read through its segment -
    call wm_strseg              ; ES = the window's string/data segment. Only
    mov cx, [es:bx + AM_ONCMD]  ; HERE: the About arm reads no set at all, and
    pop es                      ; DI is ui_bill's to clobber below (kernel
.cbok:                          ; size pass 10, -3)
    jcxz .app_done              ; a handler withdrawn while the lock was down
                                ; (wm_about_set 0 / MENU_SET in the gap) must
    mov bp, cx                  ; not be called at offset 0 (SPEC.md 12.2).
    call ui_bill                ; The resolution above is OUTSIDE the billing
                                ; bracket now, so a withdrawn handler is
                                ; charged nothing at all instead of ~0, and
                                ; wm_strseg's microseconds go unbilled. A wash
.app_done:
    jmp gfx_unlock

; the base CMD_* of each kernel-dispatched bar cell (SPEC.md 12.3): the
; System menu, CMD_ABOUT, then Locator's File, CMD_CLOSE - ui_dispatch's
; `.kernel` arithmetic, which was a table here (ui_loc_base) until kernel size
; pass 20. There is no Builtins cell on either build (SPEC.md 14.6, 14.8): its
; two launches are packages now and its third, Disk, is the desktop's own
; drive zones
%if CMD_ABOUT != 1 || CMD_CLOSE <= CMD_ABOUT + MENU_LOGO_N - 1 || CMD_CLOSE - CMD_ABOUT > 127
  %error "ui_dispatch's .kernel builds cmd as item + 1 (CMD_ABOUT) and adds CMD_CLOSE - CMD_ABOUT to AL for Locator's File cell"
%endif

; -----------------------------------------------------------------------------
; [ui_pcmd] - one of the kernel's own menu commands, DEFERRED (SPEC.md 13)
; a poster stores the CMD_* in [ui_pcmd] and bumps [ui_post]; ui_task step 3
; spends it (there is no ui_post_cmd routine any more - see the note below)
;
; inst_launch_post's counterpart for the commands that are not launches, and
; it is load-bearing rather than stylistic. gfx_lock is a NON-RECURSIVE spin
; released only by the UI task (SPEC.md 7), and a window callback - a
; W_ONCLICK, or an AM_ONCMD handler reached through the bar (SPEC.md 12.2) -
; already holds it. Such a handler calling ui_cmd's CMD_CLOSE or CMD_REBOOT
; would take a lock it is standing on and hang the machine dead: no beep, no
; watchdog, no recovery. One word store here, drained by ui_task step 3 with
; nothing held.
;
; It also keeps the billing honest. ui_dispatch's .app route captures the
; owning instance BEFORE calling the handler and charges it AFTER; CMD_CLOSE
; is the first menu command that can free that very record, so running it
; inline would write cycles into a slot that had just been released.
;
; [ui_pcmd] lives in .text, not .bss: ui_task reads it on its first pass,
; though .bss would read 0 there too (SPEC.md 10: the image's zero padding).
; -----------------------------------------------------------------------------
; (ui_post_cmd's one caller was STIKMENU.DRV's stm_pick, which writes its two
; stores out now - kernel size pass 14. The contract above is unchanged: one
; word store and one bump, drained by ui_task step 3 with nothing held.)
ui_pcmd:    dw 0                ; posted CMD_*, 0 = none (see above)
kbd_ovb     db 0                ; SPEC.md 9.8: a beep the keyboard ISR has
                                ; asked for and no pass has sounded yet.
                                ; .text with a real initialiser for
                                ; kbd_armed's reason - the ISR reads it on the
                                ; machine's first keystroke. HERE and not
                                ; beside kbd_ovn in mouse.inc (kernel size pass
                                ; 16): the byte moved puts mou_isr .. ui_task
                                ; back at their measured parity with no pad
%ifndef KERN_BIG                ; (kern_big's is in wm.inc, above wm_hit_ttl_b)
menu_dropd  db 0                ; a pull-down is on the screen (SPEC.md 9.6.3).
                                ; In .text with a real initialiser rather than
                                ; in .bss, for fdlg_win's reason: -f bin zeroes
                                ; nothing and this is read on the machine's
                                ; very first arrow key. HERE, after ui_task,
                                ; and not at menu_drop's foot (kernel size pass
                                ; 16): the byte moved puts kern_small's ui_task
                                ; back on its measured parity with no pad
%endif

; =============================================================================
; The Task Manager, which lives on the system disk (SPEC.md 28)
;
; It was a built-in kind and is a package now, so the chip menu's item cannot
; be an app_launch. What it does instead is what a Disk window's double-click
; does, with the navigation added: bank the current volume and directory,
; mount A:, go into SYSTEM, find TASKMGR.O88 in the snapshot by name, run the
; loader, put the volume back. drv_boot does the same dance for a .DRV and
; for the same reason - every file name resolves in the CURRENT directory
; (SPEC.md 19.2), which is wherever the user last browsed to.
;
; SYSTEM is a SECOND navigation (SPEC.md 28.3), so the file costs two mounts
; rather than one - the folder has to be listed before its cluster is known.
; That is the price of the kernel's own applications not being loose in the
; root of the user's disk, it is paid once per chip-menu open, and it is
; small beside the seven kilobytes of package that follow it.
;
; **The item stays live, and it says why when it fails.** Greying it would
; mean answering "can this be loaded?" without loading it, and the only
; honest test is the load itself - no disk, a disk without the file, a full
; instance table, a heap too fragmented to hold seven kilobytes. SPEC.md 47
; rule 3 is explicit that a control greys on a FACT and never on a guess, so
; this one is always clickable and the failure is a notice with the reason in
; it. That is also the only reporting channel here: a Disk window's load
; failures land in its status line, and a menu item has no status line.
;
; It is a SINGLETON from this menu, which it was as a kind. Loading a second
; copy would cost another seven kilobytes and another task slot to say the
; same thing twice, so an already-open one is fronted instead. A double-click
; on TASKMGR.O88 in a Disk window is unaffected and still opens as many as
; you like - that is the package rule, and this is the menu item's rule.
; =============================================================================
TOASTRUN ui_s_nofile
             db 'Not in '        ; ONE 'SYSTEM',0 serves both the
ui_s_tmdir:  db 'SYSTEM', 0      ; folder name and the tail of the notice that
                                 ; says the file is not in it - two labels
                                 ; over one `db`, so nothing may be inserted
                                 ; between these two lines. The folder it
                                 ; lives in (SPEC.md 28.3), on the system disk
                                 ; and the apps disk alike - the menu cannot
                                 ; know which is in the drive. The message
                                 ; is a toast, which TOASTRUN holds to
                                 ; TOAST_MAX - and a path spelled out in
                                 ; full would not fit it
TOASTEND
ui_s_tmfile: db 'TASKMGR.O88', 0
ui_s_tmname: db 'TaskMgr', 0     ; the 16-byte header name inst_set_name_x
                                 ; copied into the record - what identifies
                                 ; an already-running one

; -----------------------------------------------------------------------------
; The DESCRIPTOR (SPEC.md 28.3.2): everything ui_sys_open needs to say about
; ONE system package. Six words in .text, one per surface the routine touches.
;
; It exists because the Wire's desktop zone (SPEC.md 26.7) opens a package out
; of SYSTEM by exactly the Task Manager's route - front the running instance
; by name, else bank the volume, mount the boot disk, step into SYSTEM,
; ld_run_name, put the volume back, and say why in a TOAST on failure - and a
; second copy of eighty bytes of that is the kind of copy that drifts.
; -----------------------------------------------------------------------------
UO_FILE  equ 0                  ; dw -> the 8.3 file name, in SYSTEM
UO_NAME  equ 2                  ; dw -> the 16-byte header name a running
                                ;       instance carries (SPEC.md 20.2)
UO_SIZE  equ 4
; A failure is a TOAST now (kernel size pass 4), exactly what a Disk window's
; launch says: `No system disk in A:`, `Not in SYSTEM`, or the Disk
; window's own fm_stattab verdict. It used to be a notice WINDOW with a title
; and a lead line naming the program - the Task Manager predated toasts
; (SPEC.md 59) - so the descriptor carried a title, a lead line, a verdict
; table and a not-there string, and the service zone's driver registered its
; own lead line. The user has just clicked the thing; the toast need not name
; it.

ui_d_tm:
    dw ui_s_tmfile, ui_s_tmname
%ifndef KERN_SMALL
; ...and the DESKTOP SERVICE zone's (SPEC.md 26.7), whose two words are .bss
; the registering driver filled: the file it launches and its package's
; header name.
ui_d_svc:
    dw desk_svc_file, desk_svc_name
%endif

; -----------------------------------------------------------------------------
; ui_tm_open / cw_ui_svc_open - front a system package, or load it off the
;                               system disk (SPEC.md 28.3, 26.7)
; in:  nothing; UI task, no lock held
; out: nothing (all registers preserved)
;
; cw_ui_svc_open is FAR: its one caller is desk.inc's service zone, which is
; `.cold`, and it was a near entry behind a kernel.asm shim of its own that
; did nothing but `call` it and `retf` (kernel size pass 13: one body, -2)
; -----------------------------------------------------------------------------
%ifndef KERN_SMALL
cw_ui_svc_open:
    mov word [ui_desc], ui_d_svc
    call ui_sys_open
    retf
%endif
ui_tm_open:
%ifndef KERN_SMALL
    mov word [ui_desc], ui_d_tm ; ...and on into the body. kern_small has no
%endif                          ; service zone, so ui_d_tm is the only value
                                ; [ui_desc] ever holds there and its resting
                                ; value already is it (kernel size pass 13, -6)

; -----------------------------------------------------------------------------
; ui_sys_open - the body both of them are
; in:  [ui_desc] -> a descriptor above, stored by the entry; UI task, no lock
;      held. Banked in .text for the same reason [ui_tm_cwd] is: this is
;      UI-task-only and one load at a time, and every register below is
;      spoken for - so the entries store it themselves rather than handing it
;      over in an SI they then had to save (kernel size pass 10, -5)
; out: nothing (all registers preserved)
; -----------------------------------------------------------------------------
ui_sys_open:
    call kent_bp                ; = push ax/bx/cx/dx/si/di/bp. CX/BP/ES too:
                                ; ld_run_body is documented as "loader_run
                                ; saves regs", and loader_run pushes exactly
                                ; these three around it - its failure exits
                                ; return with ES = LOW_SEG or a just-freed
                                ; region segment
    push es

    ; ALREADY RUNNING? front it and stop. The running instance of
    ; [ui_desc]'s package, by the name in its instance record - by NAME and
    ; not by a remembered window pointer, because a window slot is reused: a
    ; pointer banked at load time names some other app's window the moment
    ; this one closes, and fronting that is a bug with no symptom until
    ; someone notices the wrong window coming up. It was ui_sys_find, a
    ; routine of its own with this as its one caller; written here its
    ; call, its two `ret`s and its `stc` go, the miss FALLING into .load
    ; (kernel size pass 17). kent_bp banked every register it writes.
    mov bx, [ui_desc]           ; DX = the name to match, hoisted out of the
    mov dx, [bx+UO_NAME]        ; scan: nothing in the loop writes it
    mov di, inst_tab - I_RECSZ  ; ...over inst_next, the table's own walk: off
    cld                         ; (the name compare's lodsb, below)
.scan:                          ; the end is CF = 1, none open, the load
    call inst_next              ; (kernel size pass 18, -1 against the CX
    jc .load                    ; count and the `add` / `loop` tail)
    cmp byte [di+I_STATE], 1
    jne .scan
    test byte [di+I_KIND], KIND_PKG
    jz .scan
    mov si, dx                  ; THE RECORD IS NOT WALKED, so DI needs no
    lea bx, [di+I_NAME]         ; bank: BX = its name less ours, and the byte
    sub bx, dx                  ; that pairs with the one lodsb just took is
.cmp:                           ; [bx+si-1] (kernel size pass 21, -3 against
    lodsb                       ; the push/pop and the `inc di`). DS:SI, the
    cmp al, [bx+si-1]           ; kernel's name (kernel size pass 18: `mov
    jne .scan                   ; al, [si]` and its `inc si` were a byte more)
    or al, al
    jnz .cmp                    ; DI = its record: found
    mov bp, inst_restore        ; un-minimize and show - the app_launch cap
    call ui_lcall               ; path's rule, and now literally its code (BP
                                ; is on the stack above and comes back at .out)
    jmp .out                    ; (short wherever it reaches: ROM_PKG's arm
                                ; below is what can push it past 127)
.load:
%ifdef ROM_PKG
    ; THE ROM'S COPY FIRST (docs/plans/ROM-PLAN.md 4.3, SPEC.md 2.10.5): a
    ; kern_small ROM carries the Task Manager's image, and OSAPI_PKG_START's
    ; image arm launches a package from a far pointer by COPYING it - the
    ; same checks, claim and entry call as the disk, with a `rep movsb` where
    ; the read was. So the menu item works with the system disk out of the
    ; only drive. Any refusal falls through to the disk, which says why -
    ; and on a kernel whose `.cold` is in RAM rom_mfp is rom_none, which
    ; refuses PKG, so no test of [api_coldseg] is needed first (kernel size
    ; pass 12). SI and AL are dead on the disk arm (kent_bp has them)
%if UO_FILE != 0
  %error "boot/osrom.asm's rom_pkg reads [ui_desc]'s name as its FIRST word"
%endif
    mov al, ROMF_PKG            ; [ui_desc]'s package - the ROM reads the
    call far [rom_mfp]          ; descriptor's 8.3 name itself, its key and the
                                ; name the package is told it was launched as -
                                ; and LAUNCHED: the ROM runs ldf_ld_pkg_start
                                ; on its image, so CF is that far entry's
                                ; (kernel size pass 12)
    push ds
    pop es                      ; (ldf_ld_pkg_start's own note: nothing below
    jnc .out                    ; may inherit the ES a failure leaves)
.disk:
%endif
    call inst_where             ; bank where the user was: AX = the directory
    CLU_STX ui_tm_cwd           ; cluster, DL = the drive. Two module words
    mov [ui_tm_drv], dl         ; rather than the stack, because this is
                                ; UI-task-only and one load at a time, like
                                ; ld_fp. (inst_where is osapi_file_here's own
                                ; question, without the slot's register
                                ; shuffle: kernel size pass 18, -1. DH is the
                                ; caller's instance after it, and nothing
                                ; below reads DH)

    mov dl, [dsk_bootvol]       ; the disk we booted from - A: on a floppy
                                ; machine, where this byte is 0 and this is
                                ; the `xor dl, dl` it replaced, and the
                                ; installed PARTITION on a machine that boots
                                ; from its hard disk (SPEC.md 52.10.3)
    xor ax, ax                  ; ...at its root, where SYSTEM lives
    CLU_HI0R ax
    call dsk_chdir_q            ; QUIET (SPEC.md 18.9/28.3.1), which this could
                                ; not be until ld_run_name existed. It was a
                                ; full disk_mount, and the reason written here
                                ; was that this is the one caller that needs a
                                ; LISTING - it handed the loader a directory
                                ; index. SPEC.md 21.4 took that away and
                                ; nobody re-asked the question, so all three
                                ; of this routine's mounts went on paying for
                                ; a scan, a sort, an ASSOC.DAT read and an
                                ; icon harvest that nothing below looks at
    mov si, ui_s_nodisk
    jc .fail
    ; INTO SYSTEM (SPEC.md 28.3) on the volume just mounted. No such folder
    ; - or entering it failing - reads to the user as the file not being
    ; there, because it is not: every refusal below goes to .nofile. It was
    ; ui_tm_sysdir, with this as its one caller (kernel size pass 17: its
    ; call, `stc`, `ret` and the caller's own `mov si` go).
    ;
    ; The folder's first cluster comes out of dskw_stat, which walks the
    ; directory SECTORS, and not out of dsk_find_name, which reads the
    ; snapshot a FULL mount published. That is drv_find's move (SPEC.md
    ; 19.6) for the same reason: the listing is the expensive half of a
    ; mount and this is the only thing that ever wanted it here.
    ; dsk_chdir_q then re-runs the validated pipeline over the folder with
    ; the scan, the sort and the icon harvest skipped, because ld_run_name
    ; does not read a listing either (SPEC.md 21.4).
    ;
    ; The attribute test is what stops a FILE called SYSTEM being walked as
    ; a directory. It is the RAW byte off the disk rather than dsk_synth's
    ; type word, so - exactly as with a hidden .DRV - a SYSTEM folder that is
    ; marked hidden or system is found here where the listing's species
    ; filter would have dropped it (SPEC.md 19.6).
    mov si, ui_s_tmdir
    call COLD_SEG:dwf_dskw_stat ; AL = the raw attribute, BX = first cluster
    jc .nofile
    test al, 0x10               ; a subdirectory, not a file of that name
    jz .nofile
    xchg ax, bx                 ; its first cluster (BX is reloaded below)
    CLU_TAX or                  ; (AX:[dsk_ch], dskw_stat_x's - 19.12.3)
    jz .nofile                  ; 0 is the root: a directory entry naming it
    mov dl, [dsk_bootvol]       ; would be a loop, not a folder. The DRIVE is
    call dsk_chdir_q            ; the one just mounted: this was `xor dl, dl`
    jc .nofile                  ; once, and on an installed machine it walked
                                ; into SYSTEM's cluster on the FLOPPY
    mov bx, [ui_desc]

    and word [ld_pwin], 0       ; no poster: this is not a Disk window's load,
    mov si, [bx+UO_FILE]        ; and so not loader_run either - there is no
    call COLD_SEG:ldf_ld_run_name ; BY NAME (SPEC.md 21.4): no listing to build
                                ; and none to refresh, and no status line to
                                ; correct either ([ld_status] is loader_run's
                                ; to write; storing it here would retitle an
                                ; open Disk window's status line for a load it
                                ; never posted). AL = LD_*; it shows the
                                ; window itself on the way out
    push ds
    pop es                      ; ld_run_body's failure exits leave ES aimed
                                ; at LOW_SEG or a freed region (see the push
                                ; list above); nothing below may inherit that
    or al, al
    jz .back                    ; LD_OK
    push ax                     ; ...and the reason, out of the same codes a
    mov bx, [ui_desc]           ; Disk window's status line uses - EXCEPT that
    cmp al, LD_EBAD             ; ld_res_name answers LD_EBAD both for a file
    jne .code                   ; that is not a package and for a file that is
    mov si, [bx+UO_FILE]        ; not THERE (SPEC.md 21.4), and those are not
    call COLD_SEG:dwf_dskw_stat ; one message to a user (SPEC.md 28.3). The
    jnc .code                   ; index resolver could tell them apart because
    pop ax                      ; dsk_find_name failed first; by name they
.nofile:                        ; (SYSTEM's own refusals above join here)
    mov si, ui_s_nofile         ; arrive as one code, so ask - on the FAILURE
    jmp short .fail             ; path only, still standing in SYSTEM, and for
                                ; the sector ld_res_name has just read.
.code:                          ; dwf_dskw_stat is a far call and answers in
    pop ax                      ; BX, so the descriptor is re-read after it
    cbw                         ; SPEC.md 20.12.4: the entry proc's own toast
    xchg ah, [ld_said]          ; is up and names the reason better - say
    or ah, ah                   ; nothing, as ld_say_status does for a Disk
    jnz .back                   ; window's load. Read-and-clear in one, and
                                ; it leaves AH = 0 for the index below
                                ; (`cbw` for the zero: AL is an LD_E* code,
                                ; 1..6 - kernel size pass 18, -1)
    mov bx, ax
    shl bx, 1
    mov si, [bx+fm_stattab]     ; the Disk window's verdicts (SPEC.md 21)
.fail:
                                ; the volume FIRST, then the toast: putting
    call ui_tm_back             ; it back touches the floppy (SI is kept)
    push ds
    pop es                      ; toast_show reads ES:SI; kret_es restores ES
    xor cx, cx                  ; TOAST_TICKS
    call toast_show
    jmp short .out
.back:
    call ui_tm_back
.out:
    jmp kret_es

; ui_tm_back - put the volume the user was on back. Clobbers AX and DX, which
; its two calls in ui_sys_open have banked already and read nothing out of
; again (kernel size pass 10, -4); SI survives, being the toast's. A
; failed remount leaves the banked volume mount-failed at its root with the
; write gate shut (not A: - the bank holds whatever drive the user was on),
; which is a survivable place to be.
ui_tm_back:
    CLU_LD ui_tm_cwd            ; AX:[dsk_ch] (SPEC.md 19.12.3)
    mov dl, [ui_tm_drv]
    jmp dsk_chdir_q             ; QUIET, on drv_vol_back's terms (SPEC.md
                                ; 51.5.2): putting the user's VOLUME back is
                                ; not putting a LISTING on screen. Every Disk
                                ; window paints from its own view cache
                                ; (SPEC.md 22.1), so nothing here is drawn
                                ; from the global snapshot, and whoever reads
                                ; it next pays for the rebuild if it is ever
                                ; needed. dsk_here_ok makes the common case -
                                ; the user was already standing in the boot
                                ; volume's root - cost no I/O at all. A
                                ; tail jump: CF is nobody's question here

ui_tm_cwd:  dw 0                ; the directory and drive to go back to. In
%ifdef OS88_FAT32
            dw 0                ; (its high word, 19.12.3)
%endif
ui_tm_drv:  db 0                ; .text, though .bss would give the same 0: A:'s root
                                ; is the right answer before the first load

ui_s_tmttl:  db 'Task Manager', 0
TOASTRUN ui_s_nodisk
             db 'No system disk in '
ui_s_nodisk_l: db 'A:', 0       ; the LETTER, stamped once by dsk_boot_from
                                ; (SPEC.md 52.10.3) - a label rather than an
                                ; offset, so rewording the message cannot
                                ; leave the stamp pointing at a space.
                                ; TWO READERS: files.inc's fm_s_swapd is
                                ; `equ` this, the formatter's swap prompt
                                ; being the only standalone 'A:' of the six.
                                ; Reword the message; do not delete the label
TOASTEND

ui_desc:    dw ui_d_tm          ; ui_sys_open's descriptor for the load in
                                ; hand. In .text with a resting value for the
                                ; reason [ui_tm_cwd] is: -f bin zeroes no .bss



; -----------------------------------------------------------------------------
; ui_cmd - act on one of the kernel's own menu commands
; in:  AX = CMD_* (0 = nothing; ignored)
; out: nothing (CMD_REBOOT never returns)
; clobbers: AX, BX, BP (internal helper of the UI task; BP is .close's
;           ui_lcall, and both callers are ui_task's own ladder)
; Runs on the UI task with NO lock held, so app commands call app_launch
; directly (SPEC.md 13/29): a new instance per launch, or - for a kind at
; its cap - front + un-minimize the existing one. A refused command beeps
; (snd_beep, SPEC.md 34.3): a failed launch (tables full), or CMD_CLOSE -
; which quits the frontmost instance - with nothing to close.
; -----------------------------------------------------------------------------
ui_cmd:
    dec ax                      ; CMD_ABOUT = 1 .. CMD_LAST (8 on small;
    cmp ax, CMD_LAST            ; 10 on big, 11 with shortcuts) are CONTIGUOUS
    jae .done                   ; (SPEC.md 13, menu.inc), so an eight-deep
    mov bx, ax                  ; compare ladder is a table walk. AX = 0 wraps
    shl bx, 1                   ; to 0xFFFF and the same unsigned compare
    jmp word [bx + .tab]        ; catches it, exactly as `or ax,ax / jz` did.
.done:                          ; CMD_SEP is entry 3 and goes to .done: it is
    ret                         ; the RULE above Hibernate (Restart on
                                ; kern_small) and dispatches to nothing
                                ; (SPEC.md 12.3)

.tab:                           ; data in .text, reached only by the indirect
                                ; jump above - fm_jmp's pattern too.
                                ; os88ovlchk cannot see an indirect
                                ; transfer, so EVERY ENTRY HERE MUST BE .text
                                ; and is
%ifdef OS88_SHORTCUTS
    dw .about, ui_clkcell.open, ui_tm_open, .done, .hiber, .reboot, .shutdown, .close, .scdel, .files, .stik
%elifdef KERN_BIG
    dw .about, ui_clkcell.open, ui_tm_open, .done, .hiber, .reboot, .shutdown, .close, .files, .stik
%else
    dw .about, ui_clkcell.open, ui_tm_open, .done, .reboot, .shutdown, .close, .files
%endif                          ; (Task Manager is ui_tm_open itself: a package
                                ; on the system disk now, SPEC.md 28 - its
                                ; `.tasks: jmp` went, kernel size pass 18, -3.
                                ; And the Control Panel is ui_clkcell's own
                                ; far call and `ret`, the same six bytes this
                                ; table reached as a `.ctrl` of its own:
                                ; kernel size pass 21, -6)

%ifdef KERN_BIG
.hiber:
    call COLD_SEG:hbf_open      ; the module first, then the window (SPEC.md
    ret                         ; 87.1) - cp_open's shape, and its refusal
.stik:
    call COLD_SEG:stm_act_x     ; the Sticky Apps menu's pick (SPEC.md 110.12):
    ret                         ; STIKMENU.DRV is still held from the drop, and
                                ; this is the lock-free half that launches,
                                ; closes, hides, arranges - then drops it
%endif
%ifdef OS88_SHORTCUTS
.scdel:
    mov ax, 0x5300              ; Remove Shortcut (SPEC.md 26.8.5) is the
    call COLD_SEG:desk_key_x    ; Delete key on the selection: CTRL.DRV does
    ret                         ; it and writes SYSTEM.CFG
%endif

                                ; (CMD_CTRL is ui_clkcell.open: see the table)
.about:                         ; THE ONE KIND ui_cmd LAUNCHES - Timer and
                                ; Bounce are packages on the apps disk (SPEC.md
                                ; 14.8) - and AL is ALREADY it: CMD_ABOUT - 1,
                                ; the `dec ax` above, is KIND_ABOUT (kernel
                                ; size pass 13, -4)
%if CMD_ABOUT - 1 != KIND_ABOUT
  %error "ui_cmd's .about takes AL = CMD_ABOUT - 1 as KIND_ABOUT"
%endif
    call app_launch             ; takes its own locks; out CF = tables full
    jnc .done
.beep:
    jmp snd_beep                ; audible refusal (SPEC.md 34.3)

.files:
    call COLD_SEG:fmf_files_open ; fronts, creates or moves a file-manager
    ret                         ; window (SPEC.md 22.1); locks internally -
                                ; and `call`/`ret` for .ctrl's reason

.close:
    mov bp, .close_lk           ; under the gfx lock, ui_lcall's - BP is
    jmp ui_lcall                ; nobody's here: both callers are ui_task's
.close_lk:                      ; and neither holds anything in it
    call wm_top                 ; BX = frontmost visible, 0 if none
    or bx, bx
    jz .beep                    ; nothing to close: audible refusal (34.3)
    jmp app_close_win           ; in: BX; quit its instance (SPEC.md 29)

.shutdown:
    call COLD_SEG:cpf_shutdown
    ret

.reboot:
    xor al, al                  ; the System menu's Restart FLUSHES: the user
                                ; is quitting the GUI from the bar, and the
                                ; panel they may have left open is a window
                                ; they can see
; ...and its OTHER entry point, ui_reboot_post's deferred one (SPEC.md 20.10).
; A label rather than a routine: the body below never returns, so there is
; nothing for two callers to disagree about.
;
; in: AL = 0 flush the Control Panel first, non-0 skip it (SPEC.md 20.10).
; The flag is the CALLER'S statement about the disk, not a preference: a
; driver's dialog that has just asked the user to remove the floppy knows the
; write cannot land, and the kernel has no way to work that out for itself.
ui_cmd_reboot:
    or al, al
    jnz .nosave                 ; ...and then nothing on this path touches a
                                ; disk at all: drv_shutdown's detaches are
                                ; memory and ports (hd_cfg_mark stages its
                                ; blob and writes nothing - SPEC.md 51.9)
    call COLD_SEG:cpf_cp_flush_close ; the OTHER way the panel stops existing
                                ; (SPEC.md 31.8). Before the lock, because a
                                ; disk write is not something to do with the
                                ; GUI already torn down - and before vid_text,
                                ; so a failure still has a screen to have
                                ; happened on
.nosave:
%ifdef OS88_DRIVERS             ; (kern_small loads none: driver.inc's note)
    call COLD_SEG:drv_shutdown_x ; detach every loaded driver (SPEC.md 51.2):
                                ; int 19h resets no hardware, so a hooked
                                ; card would ride the reboot with its vector
                                ; pointing into a heap the next boot reuses
                                ; and an auto-init DMA still running. Before
                                ; sched_unhook, because the unload WAITS on
                                ; the worker's death, which needs the
                                ; scheduler alive - and before the lock,
                                ; because that wait yields
%endif
    call gfx_lock               ; never released - the GUI is done
    call vid_reboot             ; a text mode on the primary AND on whichever
                                ; card int 10h is going to print on after the
                                ; int 19h below (SPEC.md 39.20.1)
%ifndef NO_FDDPARK
    jmp sched_unhook            ; restores int 08h/0Ch (unhooks the mouse too)
                                ; and then falls into 18.100's park and the
                                ; int 19h at its tail - ONE exit path for the
                                ; GUI, which is why this is a jmp and there is
                                ; nothing after it.
                                ;
                                ; The FDC is hardware too (SPEC.md
                                ; 18.100). int 19h resets none of it, so the
                                ; next boot reads drive B's head where this
                                ; session left it - which costs 18.97's probe
                                ; its fast path on every restart after any use
                                ; of B:, and can hand it the ST0 that retires
                                ; the drive outright (18.97.4). It recalibrates
                                ; each claimed unit through the ROM's own int
                                ; 13h - AFTER sched_unhook, so no task can be
                                ; switched in mid-BIOS-call
%else
    call sched_unhook           ; restores int 08h/0Ch (unhooks the mouse too)
ui_rb_go:                       ; the last instruction of the GUI, and a name
                                ; for it: tests/fddpark.py breaks HERE to read
                                ; the FDC the way the next boot will find it,
                                ; which is the only window in which that state
                                ; exists to be read. On the DEFAULT arm that
                                ; instruction is dsk_rb_go, at the tail of
                                ; 18.100's park in .cold
    int 0x19
    jmp ui_cmd_reboot           ; unreachable; int 19h does not return
%endif

; -----------------------------------------------------------------------------
; ui_reboot_post - a door cell (SPEC.md 20.10). AL in, no answer.
;
; AL = 0 restart the way the System menu does, flushing the Control Panel's
; settings on the way out; AL non-0 restart WITHOUT going near a disk. The
; second is for a caller that has just asked the user to take the floppy out -
; the hard disk installer's Restart (SPEC.md 52.10.6) is the case it exists
; for, and there the flush is a mount of an empty drive, seconds of frozen UI
; under a stopped cursor, and a toast telling the user to put back the disk
; they were told to remove.
;
; POSTS a restart; it does not perform one. Every caller of this slot is a
; window callback or a Control Panel page, and all of those run on the UI task
; WITH THE GFX LOCK HELD - while the path above takes that lock itself and,
; before it, waits for every driver's worker to die (SPEC.md 51.2), a wait
; that yields to a task which may want the lock. Called inline from a callback
; it is a deadlock with the machine half torn down.
;
; So it sets a byte and returns, and ui_task spends it at the top of its pass
; where nothing is held - the same reasoning that runs the app menu's Close
; inline in ui_dispatch (SPEC.md 12.7). A second post before the first is
; spent is the same restart, which is why this is a flag and not a count.
;
; Two posts that DISAGREE about the flush settle towards not touching a disk,
; and that is not "the safe default" wearing a disguise: a caller asking to
; skip is reporting a FACT nobody else has - the drive is empty - while a
; plain post is merely not saying anything about it. Unreachable today, there
; being one caller; written down because the rule has to be somebody's.
; -----------------------------------------------------------------------------
ui_reboot_post:
    pushf                       ; ...AND THE FLAGS, which this cell used to
                                ; preserve by ACCIDENT: it was two mov's, and a
                                ; mov touches none. The tests below do. A
                                ; package's entry proc hands CF back to the
                                ; loader, so a stray one aborts a launch -
                                ; wm_snap's own bug (SPEC.md 11.94), and the
                                ; reason a slot's contract is never widened
                                ; quietly
    cmp byte [ui_rebootq], UI_RBQ_NOFLUSH
    je .out
    push ax
    cmp al, 1                   ; CF = 1 for AL = 0, the flushing post...
    mov al, UI_RBQ_NOFLUSH
    sbb al, 0                   ; ...so AL = FLUSH for it and NOFLUSH for any
    mov [ui_rebootq], al        ; other: one store where two were (kernel
    pop ax                      ; size pass 10, -3)
.out:
    popf
    ret
%if UI_RBQ_NOFLUSH - UI_RBQ_FLUSH != 1
  %error "ui_reboot_post computes FLUSH as NOFLUSH minus a borrow"
%endif

; -----------------------------------------------------------------------------
section .bss

ui_rebootq: resb 1              ; 0 = nothing owed, else UI_RBQ_* - a restart
                                ; is owed AND whether it may touch a disk on
                                ; the way out (SPEC.md 20.10)

ui_ev:      resb 8              ; popped event record (EV_TYPE/A/B/C)
ui_click_t: resw 1              ; EV_C of the event being dispatched: the
                                ; click's birth tick (valid during dispatch,
                                ; which always stores before handlers read)
ui_tclkt:   resw 1              ; birth tick of the last title-bar press, and
ui_tclkw:   resw 1              ; the window it landed on (0 = none recorded):
                                ; ui_tdbl's pair, SPEC.md 11.95
ui_post:    resb 1              ; SPEC.md 13.13: HAS ANYTHING BEEN POSTED? The
                                ; OR of the fifteen deferred-work flags, set
                                ; beside each of them and cleared before the
                                ; walk. It arrives 0 (SPEC.md 10), and a
                                ; stray non-zero would cost one walk. A
                                ; setter may `inc` it (four bytes against the
                                ; store's five): only NON-ZERO is read, and the
                                ; one way inc misses - exactly 256 posts
                                ; between two walks wrapping it to 0 - costs
                                ; what any forgotten post costs, the tick's
                                ; sweep below, 55 ms
ui_armr:    resb 1              ; which box [ui_armw] is armed on: wm_hit's AL, 2 = close,
                                ; 3 = minimize. Both halves are compared at the
                                ; release, because the two boxes share a title
                                ; bar and two windows' boxes can share a point
%if ui_armr - ui_post != 1
  %error "ui_armr must follow ui_post: ui_task's content press arms both with one word store"
%endif
ui_lastt:   resw 1              ; SPEC.md 13.12: the [ticks] value the last pass
                                ; ran the time-driven steps at. -f bin zeroes
                                ; no .bss, but garbage here costs one extra
                                ; pass and nothing else - it is an EQUALITY
                                ; test against a free-running word, so there
                                ; is no ordering to get wrong and no wrap to
                                ; survive
ui_armw:    resw 1              ; SPEC.md 13.5: the window a chrome press is
                                ; ARMED on, 0 = nothing armed. A window pointer
                                ; is never 0, so 0 is the sentinel and .bss
                                ; arrives zeroed (kernel.asm) - ui_tclkw's
                                ; convention exactly
ui_drain:   resw 1              ; SPEC.md 10.2: dispatches left in this pass -
                                ; read and written as its LOW BYTE only (a
                                ; word for ui_dragx's alignment below)
%ifdef KERN_BIG
ui_dragx:   resw 1              ; SPEC.md 13.8.2: the point W_ONDRAG was last
ui_dragy:   resw 1              ; delivered at, seeded at the press with the
                                ; point W_ONCLICK was given. Only meaningful
                                ; while [ui_armw] is set and [ui_armr] is 0,
                                ; which is why nothing clears it - the arm
                                ; re-seeds it every time. [ui_dragy] = a
                                ; window record is also OSAPI_WM_DESK DRAG's
                                ; POST (SPEC.md 11.103.6), compared with the
                                ; window pressed after W_ONCLICK returns - the
                                ; press's seed is what makes an earlier post
                                ; move nothing (an ARMED press still sees one
                                ; W_ONDRAG at an unmoved point)
ui_armlit:  resb 1              ; SPEC.md 13.8.1: is that box currently DRAWN
                                ; down? THE GLASS ALWAYS SHOWS THIS BYTE - that
                                ; is the invariant the whole feature rests on,
                                ; and wm_chrome_relit is what keeps it true
                                ; across a repaint. ui_lit_go, the body of
                                ; ui_lit_on/off, is the only writer that
                                ; also draws
%endif                          ; KERN_BIG
ui_dragwin: resw 1              ; window being dragged
ui_startx:  resw 1              ; mousedown position (drag origin)
ui_starty:  resw 1
ui_origx:   resw 1              ; window frame position at drag start
ui_origy:   resw 1
ui_curx:    resw 1              ; where the outline currently sits
ui_cury:    resw 1
ui_dragw:   resw 1              ; frame size, cached across the drag
ui_dragh:   resw 1
ui_rzx:     resw 1              ; SPEC.md 11.90.3: the window's rect before
ui_rzy:     resw 1              ; ui_grow's commit rewrote it, so the repaint
ui_rzw:     resw 1              ; can tell a pure shrink from a move or a grow
ui_rzh:     resw 1
%if ui_origy - ui_origx != 2 || ui_curx - ui_origx != 4 || ui_cury - ui_origx != 6 || ui_dragw - ui_origx != 8 || ui_dragh - ui_origx != 10 || W_Y - W_X != 2 || W_W - W_X != 4 || W_H - W_X != 6
  %error "ui_track copies ui_origx..ui_dragh as six consecutive words, the last four from W_X..W_H"
%endif
%if ui_startx - ui_dragwin != 2 || ui_starty - ui_dragwin != 4 || ui_origx - ui_dragwin != 6
  %error "ui_track stores ui_dragwin, ui_startx and ui_starty by STOSW, ending on ui_origx"
%endif
%if ui_starty - ui_startx != 2 || ui_origy - ui_origx != 2 || mouse_y - mouse_x != 2
  %error "ui_trk_ax indexes x/y pairs by BX = 0/2"
%endif
%if ui_dragh - ui_dragw != 2 || vid_h - vid_w != 2 || W_Y - W_X != 2
  %error "ui_grow_clamp indexes width/height pairs by DI = 0/2"
%endif
%if ui_rzy - ui_rzx != 2 || ui_rzw - ui_rzx != 4 || ui_rzh - ui_rzx != 6
  %error "ui_grow copies W_X..W_H into ui_rzx..ui_rzh as four consecutive words"
%endif

section .text

%ifdef OS88_SNDCARD
; SOUND.DRV's private modal bridge (SPEC.md 34.15): cursor refcounts and
; event draining stay with the kernel's owner. Driver never knows offsets.
; in:  AL = 0 the popup is up (spend the freeze, show the arrow), 1 hide the
;      arrow, 2 poll the pointer, 3 drain the modal mouse edges
; out: AL = 2's buttons, CX/DX its x/y; DS preserved. ES, BX, SI, DI and BP
;      are NOT - every routine called below preserves them, bar 3's DI, and
;      volume_popup (drivers/sound/volume.inc), the one caller, holds nothing
;      in any of them across a bridge call: kernel size pass 14 took the five
;      pushes off (10 bytes). A second caller that needs one banks it itself
ui_volume_service:                  ; (SOUND.DRV far-calls KERNEL_SEG:this - DI
                                ; at SNDV_MIXPOP is its offset, R3: the 4-byte
                                ; far pointer it was went, kernel size pass 19)
    push ds
    KDS
    push ds                     ; ES = the DS just loaded (KES re-read
    pop es                      ; [cs:k_dsel] on kern_mega: kernel size pass
                                ; 22, -3)
    cmp al, 2                   ; AL = 0..3, and nothing else reaches here:
    je .poll                    ; one compare splits the four (pass 14: 2)
    ja .drain
    cmp al, 1
    je .hide
    call fpg_finish             ; discovery is over, even while the menu stays
    cmp byte [cur_shape], CUR_BUSYSH
    jne .arrow
    mov al, [cur_shprev]
    call cur_shape_set
.arrow:
    call cur_unlazy
.show:
    call cursor_show
    jmp short .out
.poll:
    pushf                       ; the three reads as one instant (an ISR
    cli                         ; between them would pair one packet's x with
    call osapi_mouse.live       ; the next's y): OSAPI_MOUSE's own tail is
    popf                        ; exactly those three loads and a `ret`
                                ; (pass 14: 8 bytes)
    cmp byte [cur_level], 0
    jl .out                    ; dismissal has already hidden the arrow
    cmp cx, [cur_drawn_x]
    jne .move
    cmp dx, [cur_drawn_y]
    je .out
.move:
    call cursor_hide
    jmp short .show
.drain:
    mov di, ui_ev
    call evq_drain
    jmp short .out
.hide:
    call cursor_hide            ; ...and falls into the exit
.out:
    pop ds
    retf

%endif                          ; OS88_SNDCARD

; ui_clkcell - a press in the clock's field (SPEC.md 12.1, 34.15): the speaker
; at the field's right end when it is showing - a toast can hide it - and the
; Control Panel's Date/Time page anywhere else (and, on a kernel with no
; sound card, the page alone). UI task, no lock held.
; in: CX = the press's x;  clobbers AX, BX, CX, DX, SI, DI, ES
;
; ui_clkcell.open is ui_cmd's CMD_CTRL: the panel on whatever page it last
; showed, through the same far call and `ret`. NOT app_launch: the panel's
; code is a file (SPEC.md 2.8.4), so opening it can fail for a reason
; app_launch knows nothing about. And NOT a far tail jump: cpf_cp_open ends in
; retf and neither caller does, so the retf would pop a NEAR frame as CS:IP -
; a wild jump, and os88ovlchk refuses it
;
; **THE SPEAKER'S HIT TEST IS SOUND.DRV'S** (kernel size pass 14, at the
; owner's word): the driver is handed the press AND the speaker's x and answers
; CF = 1 for a press that is not on its 24 pixels - and so does
; drv_pkg_call_x when no SOUND.DRV is published, so a press in the instant
; between the driver going and the bar recomposing opens the Date/Time page
; where the speaker was (the clock is drawn there a moment later anyway).
; The speaker's x travels with every press rather than being remembered by
; the driver, so a driver re-mounted before the bar recomposes still hits.
ui_clkcell:
%ifdef OS88_SNDCARD
    cmp byte [menu_mixcap+1], SND_CAP_MIXER >> 8    ; 0, 0200h or 0FFFFh:
    jne .date                   ; the high byte says which
    mov dx, [menu_mixx]         ; DX = the speaker's left x, CX the press's
    push ds
    pop es
    mov di, ui_volume_service   ; the bridge, KERNEL_SEG's (R3)
    mov bx, DRVC_SOUND*256 + SNDV_MIXPOP ; SNDV_MIXPOP, no graphics lock held
    call drv_pkg_call_x
    jnc .r                      ; the speaker's: the popup has run (or said
.date:                          ; why not)
%endif
    mov byte [cp_sel], CP_ITIME ; page (SPEC.md 31.5); no lock held here, so
.open:                          ; (ui_cmd's CMD_CTRL enters HERE)
    call COLD_SEG:cpf_cp_open   ; cp_open is app_launch with the module load
.r:                             ; in front of it (SPEC.md 2.8.4) - and it owns
    ret                         ; the refusal, beep or toast
section .text
