; =============================================================================
; EXTD.DRV - the extended desktop's placement policy (SPEC.md 39.19.6), an
; on-demand module (SPEC.md 2.8) held for exactly as long as [vid_dmode] asks
; for Extend. kern_big's alone: kern_small has no second display at all.
;
; WHAT IS HERE is the half of SPEC.md 39.13-39.19 that runs on a DECISION -
; bringing display 1 up (vid_disp_init's Extend arm), where a window lands
; when it is put down on the other card or across the seam (39.16.3), which
; display a window is told it is on (39.16.4.1) and the fsx bracket's
; collapse and restore (39.18) - and, since the second wave, every other
; second-display ARM that runs at the rate of a user's action: the other
; card's ground in a whole-desktop repaint (39.14.4), the zoom and fullscreen
; boxes of a window's own display (39.17), the kind and geometry a window is
; told (wm_kind_now, OSAPI_WM_DISPLAY), a drag's floor on the other card
; (39.16.2) and fsx's caps and kind for the bracket's display (39.18.2).
; What is NOT here is everything that runs per
; primitive, per glyph cell or inside the mouse ISR - GFXDISP, font_ch_cut,
; cur_move_multi - because a far call under every primitive of an extended
; machine is the wrong trade, and that half is generalised in place rather
; than gated anyway.
;
; THE INVARIANT: [vid_ndisp] > 1 only while this image is mounted. The one
; routine that makes it 2 is ext_extend_b below (and vid_fsx_leave, also
; here, restoring it), so it cannot happen without the image; and EXF_SYNC
; drops the image only once the relayout has put [vid_ndisp] back to 1. Every
; kernel caller therefore either sits behind a [vid_ndisp] test it already
; had, or is content with mod_gone's CF = 1, registers preserved, as the
; one-display answer - and the kernel calls the slot straight, with EXTCALL:
; no thunk, no mod_need on the path, nothing to hook or unhook.
;
; DS = KERNEL_SEG throughout. Kernel routines are reached through `EXK name`,
; five bytes a site and nothing per routine: exk_go at the foot reads the
; target out of the word after the call and builds the far frame, and the
; routine's own near `ret` lands on cw_kretf - dockmod.inc's device, so the
; image costs no resident shim. The two kernel routines that are a pointer
; walk (vid_ctx_ptr, vid_kind_of) have a near copy here instead, and the ones
; that have a resident far shim (cw_thm_desk) or a cell of their own
; (apic_wm_top) are far-called through it, at the same five bytes as an EXK
; and without exk_go's work. os88ovlchk
; refuses a near call either way across the boundary (its MODS list names
; `.modx`).
; =============================================================================
%ifdef KERN_MEGA                ; [CSEG x] is bare in this file, as in
 %xdefine EXM_CSEGK CSEG        ; hiber.inc: `ds:` is a non-BP operand's
 %define CSEG
%endif                          ; default already, and no [CSEG x] here has
                                ; a BP base (t_cswrite checks; kern_mega
                                ; size pass 3)
%ifdef KERN_BIG
; -----------------------------------------------------------------------------
; EXF_SYNC prefix, CALLMAC - EXTD.DRV follows [vid_dmode] (near, `%1_sync`)
; in:  [vid_dmode], [vid_ndisp]
; out: CF = 1 Extend was asked for and the image could not be had - no system
;      disk, no heap, a stamp - and [vid_dmode] is Single again, so the caller
;      owes the refusal (SPEC.md 2.8.4, 47). Registers preserved.
;
; The Control Panel's arrangement row calls it on BOTH sides of
; vid_disp_relayout: the first loads before anything moves, the second drops
; after the collapse - a DROP waits until [vid_ndisp] says the relayout has
; actually happened, which is the invariant above kept by construction. The
; boot settings reader calls it once, after SYSTEM.CFG's two arrangement bytes
; are stored and before the adapter switch that can extend (driver.inc
; drv_boot_x); a refusal there is Single, with the file left as it is.
;
; WRITTEN ONCE AND EXPANDED WHERE ITS CALLERS ARE (kernel size pass 14): it was
; `exf_sync`, a resident `.cold` far body, and its three callers are CTRL.DRV's
; arrangement row (`cxf_sync`, ctrl.inc) and the blob's drv_boot_x (`bxf_sync`,
; driver.inc). %2 is the image's far hop into `.cold` (CPXC, BSWC) for the two
; kernel routines it calls, mod_need and mod_drop - pass 13's DRV_ATTACH shape.
; -----------------------------------------------------------------------------
%macro EXF_SYNC 2
%1_sync:
    push ax
    mov al, MOD_EXT
    cmp byte [vid_dmode], 0
    jne %%need
    cmp byte [vid_ndisp], 1
    ja %%out                    ; CF = 0: still extended, drop after relayout
    %2 mod_drop                 ; (a drop of an empty row is a no-op)
    clc
    jmp short %%out
%%need:
    mov ah, [vid_avail]         ; ...but only on a machine that can EVER pair:
    not ah                      ; vid_dual_ok's fixed half, HERC and VGA|CGA -
    test ah, VID_A_HERC | VID_A_CGA ; a VGA sets the CGA bit unprobed
    jnz %%out                   ; (vid_probe_avail), so HERC|CGA is the same
                                ; test. CF = 0 (test clears it) and [vid_dmode]
                                ; kept: a SYSTEM.CFG carried from a dual
                                ; machine costs this one no read and no claim
    %2 mod_need
    jnc %%out
    mov byte [vid_dmode], 0     ; MOV keeps mod_need's CF = 1
%%out:
    pop ax
    ret
%endmacro

section .modx
; EXK name - far-call the KERNEL routine `name` (a near proc in .text) from the
; image: the target rides in the word after the call and exk_go builds the
; frame. Five bytes a site where `push cs` + a ten-byte stub per routine was
; four, so it wins from the second routine on, and it preserves every
; register and the flags both ways exactly as the stubs did.
%macro EXK 1
    call exk_go
    dw %1
%endmacro
EXT_NENT    equ 18
modx_hdr:
    dw 0x384F                   ; MOD_H_MAGIC
    db MOD_VER, MOD_EXT         ; MOD_H_VER, MOD_H_ID
    dw BUILD_NUM, MOD_STAMP     ; MOD_H_BUILD, MOD_H_STAMP (SPEC.md 2.8.2)
    dw modx_end, EXT_NENT       ; MOD_H_IMG, MOD_H_NENT
    dw modx_end - wm_lf_win     ; MOD_H_SCR: its two cells, the image's last
                                ; bytes (2.8.3) - KEPT
    dw ext_extend_b             ; EXT_EXTEND - far procs, the six whose only
    dw ui_drag_size             ; EXT_LAND     caller is their slot (or a
    dw ext_e_strads             ; EXT_STRADS   `push cs` + call in here) and
                                ;              so end in their own retf - and
                                ;              CF = 1 IN is EXT_APPLY's fit
                                ;              too, which was slot 3
    dw ext_e_dead               ; EXT_DEAD     (kernel size pass 14): the
                                ;              last entry, in slot 3 since
                                ;              pass 21 rather than leave a
                                ;              hole four bytes of .bss wide
    dw wm_fit_box               ; EXT_FITBOX   rather than behind a
    dw ext_e_kindnow            ; EXT_KINDNOW  call/retf trampoline
    dw ext_e_fsx                ; EXT_FSX
    dw ext_e_display            ; EXT_DISPLAY
    dw wm_disp_span             ; EXT_SPAN
    dw ext_e_fsrect             ; EXT_FSRECT
    dw ext_e_phase              ; EXT_PHASE (kernel size pass 14) - in slot
                                ; 10, EXT_DESK's, since that entry retired
                                ; with its one caller (SPEC.md 11.91.7): the
                                ; last entry moved in rather than leave a hole
                                ; four bytes of .bss wide (kernel size pass 20)
    dw ext_e_ylow               ; EXT_YLOW
%ifdef SEAMCUT                  ; ...and the two seam CUTS, whose bodies are
    dw ext_fcut                 ; EXT_FCUT   this image's since kernel size
%else                           ;            pass 13 (font.inc and vga12.inc
    dw ext_refuse               ;            define the two numbers; a knob
%endif                          ;            that compiles a cut out leaves
%ifndef NOBLITCUT               ;            its slot refusing, so the
    dw ext_bcut                 ; EXT_BCUT   numbering never moves)
%else
    dw ext_refuse
%endif
    dw ext_b1cut                ; EXT_B1CUT  gfx_blit1's row cut (39.14.7.3)
    dw ext_scut                 ; EXT_SCUT   gfx_scroll's column cut (39.14.7.4)
    dw ext_frame                ; EXT_FRAME: frame geometry on two displays
    dw ext_e_menu               ; EXT_MENU: a popup's clamp, an item's XOR
%if EXT_DEAD != 3 || EXT_PHASE != 10 || EXT_YLOW != 11 || EXT_B1CUT != 14 || EXT_SCUT != 15 || EXT_FRAME != 16 || EXT_MENU != 17 || EXT_NENT != 18
  %error "extmod: EXT_DEAD is entry 3, EXT_PHASE 10, EXT_YLOW 11, EXT_FCUT and EXT_BCUT 12 and 13, EXT_B1CUT 14, EXT_SCUT 15, EXT_FRAME 16, EXT_MENU 17, the last (kernel.asm, vga12.inc)"
%endif
%ifdef SEAMCUT
 %if EXT_FCUT != 12
  %error "extmod: font.inc's EXT_FCUT is not this header's entry 12"
 %endif
%endif
%ifndef NOBLITCUT
 %if EXT_BCUT != 13
  %error "extmod: vga12.inc's EXT_BCUT is not this header's entry 13"
 %endif
%endif

; THE TWO KINDS OF CALL SITE (SPEC.md 39.19.6). Two entries are GATED - reached
; only behind a resident `cmp byte [vid_ndisp], 1 / jbe` - because their paths
; are ones a one-display machine must not pay a far call on: EXT_DISPLAY is
; OSAPI_WM_DISPLAY, which Tracker asks at the top of every draw, and EXT_YLOW
; is the drag's release. Every other entry is UNGATED: far-called on every
; machine from a path that runs at the rate of a user's action - a window
; created, fitted, zoomed, dropped or made fullscreen, a whole-desktop repaint,
; an fsx bracket or one of its queries - where mod_gone's answer (CF = 1,
; registers kept) IS the one-display answer. The ungated ones that compute
; test [vid_ndisp] themselves as well, because the image stays mounted for as
; long as [vid_dmode] is Extend, and a primary that cannot pair (EGA)
; collapses the desktop to one display underneath it.
;
; WHAT STAYS RESIDENT of the same subject, and why: wm_disp_of and
; wm_disp_xw's arm, because wm_bord reaches them under every window's content
; rect (OSAPI_WM_CONTENT, again at the top of every draw) and wm_fs_vis under
; every bar and dock paint; fsx_surf's arm, which Tracker and DOT DELIRIUM ask
; per frame inside a bracket; and the two secondary-click tests in ui_task,
; six bytes each on every press. ui_drag_dead and ui_drag_phase's arm were on
; that list and are EXT_DEAD and EXT_PHASE now (kernel size pass 14): both run
; ONCE, at a drag's release, so the far call they cost a one-display machine
; is mod_gone's few dozen clocks against the repaint the release starts anyway.

ext_frame:
    jc .clip                    ; save-under: cut at outer edges, reject seams
    ; CF clear: return the left stroke of a CGA window, if x-1..x over
    ; the full frame height fits a single display. Other registers survive.
    push cx
    mov cx, ax
    dec ax
    EXK vid_span_one           ; columns x-1 and x, from the top to the foot
    pop cx
    jc .undo
    push ax
    EXK vid_disp_of
    call ext_kind_of
    cmp al, VID_CGA
    pop ax
    je .done
.undo:
    inc ax
.done:
    retf
.clip:
    mov si, ax                  ; SI = x1; vid_disp_of ANSWERS in AL
    EXK vid_disp_of
    call ext_ctx_ptr            ; DI = the display holding (x1, y1)
    mov ax, [di+VID_CTX_VX]
    cmp si, ax
    jb .refuse                      ; the dead zone: see above
    cmp bx, [di+VID_CTX_VY]
    jb .refuse
    add ax, [di+VID_CTX_CW]
    dec ax                      ; AX = the last legal x on this display
    cmp cx, ax
    jle .xok
    push ax                     ; ...and what is one column past it? BX is
    inc ax                      ; still y1, which the near-edge test above has
    EXK vid_disp_find          ; already proved is a row THIS display has - so
    pop ax                      ; a hit is a seam and a miss is the desktop's
    jnc .refuse                     ; own edge (a pop touches no flag, so CF lives)
    mov cx, ax
.xok:
    mov ax, [di+VID_CTX_VY]
    add ax, [di+VID_CTX_CH]
    dec ax
    cmp dx, ax
    jle .yok
    push ax                     ; ...the same question one row further down,
    push bx                     ; at x1 - which is this display's by the same
    mov bx, ax                  ; test. vid_disp_find takes the point in AX/BX
    inc bx                      ; and answers in AL, so x has to be put there
    mov ax, si
    EXK vid_disp_find
    pop bx
    pop ax
    jnc .refuse
    mov dx, ax
.yok:
    mov ax, si                  ; x1 BACK: the bounds arithmetic above spent AX
    clc
    retf
.refuse:
    stc
    retf

ext_e_strads:                   ; EXT_STRADS: CF = 1 not straddling, which is
    jc .apply                   ; also mod_gone's answer and the one-display
    call wm_strads              ; one. CF = 1 IN is wm_apply_wh's straddle arm
    retf                        ; (EXT_APPLY's slot until kernel size pass 21:
.apply:                         ; one entry, CF the selector, -4 .bss): the
    call wm_strads              ; two calls in one entry. CF = 1: not
    jc .r                       ; straddling, the caller's .one
    call wm_strad_fit
    clc
.r: retf
ext_e_kindnow:                  ; EXT_KINDNOW: wm_kind_now, UNGATED. The caller
    call ext_one                ; has loaded AL = [vid_kind], so one display -
    jb .r                       ; mod_gone, or this image over a collapsed
    call wm_disp_now            ; desktop - keeps the primary's kind. The
    call ext_kind_of            ; display wm_disp_now names and not
.r: retf                        ; wm_disp_of's: this decides which size a
                                ; frame is clamped against, a question about
                                ; the corner the clamps are written from, and
                                ; wm_display asks wm_disp_now too - so a
                                ; window is sized for exactly the display it
                                ; is then told it is on
ext_e_display:                  ; EXT_DISPLAY: wm_display's second arm, behind
    push di                     ; its gate. CF = 0 IN: AX/BX/CX/SI/DL for the
    jnc .size                   ; window's display, either card, CF = 1 out
                                ; when a colour one is spanned too (39.16.4.4).
    call wm_disp_now            ; CF = 1 IN is OSAPI_WM_DORIGIN (39.16.4.3):
    call ext_ctx_ptr            ; AX/DX = the ORIGIN of the same display, and
    mov ax, [di+VID_CTX_VX]     ; display 0's record holds (0, 0)
    mov dx, [di+VID_CTX_VY]
    jmp short .p
.size:
    call wm_disp_now
    push ax                     ; (AL = the display, across the span test)
    call ext_span               ; CF = 1: a colour display is spanned too
    pop ax                      ; (SPEC.md 39.16.4.4) - asked while BX is
    pushf                       ; still the window
    or al, al
    jnz .sec
    mov ax, [vid_pw]            ; display 0 IS the primary: OSAPI_VIDEO's own
    mov bx, [vid_ph]            ; four loads (kernel.asm's osapi_video), here
    mov cx, [vid_dock_y0]       ; so that this arm answers both cards and the
    mov si, MBAR_H              ; span rides out with them
    mov dl, [vid_kind]
    jmp short .sp
.sec:
    mov di, vid_ctx + VID_CTX_SZ ; DI = display 1's record, in line: AL is 1,
                                ; there being two displays at most (below),
                                ; and an exk_ hop here would be a second far
                                ; call on a package's paint path
    mov ax, [di+VID_CTX_CW]
    mov bx, [di+VID_CTX_CH]
    mov cx, bx                  ; NO DOCK, so the last row is the last row...
    xor si, si                  ; ...and NO MENU BAR, so the band starts at 0
    mov dl, [di+VID_CTX_KIND]
.sp:
    popf
.p: pop di
    retf

; ext_span - CF = 1 when window BX's frame reaches both displays and either
; is colour (VGA, EGA, VESA); every register kept (SPEC.md 39.16.4.4)
;
; THE FRAME AS IT IS NOW (wm_strads), not the landing's latch: the depth
; follows the pixels, and a resize that took the frame off the colour card
; leaves nothing of it drawn in colour. Two displays at most, so "either is
; colour" is "the other one is" whenever the asker's own display is one bit.
ext_span:
    push ax
    call wm_strads              ; CF = 1: not straddling...
    cmc
    jnc .r                      ; ...so CF = 0 out
    mov al, [vid_ctx + VID_CTX_KIND]
    call ext_colour
    jc .r
    mov al, [vid_ctx + VID_CTX_SZ + VID_CTX_KIND]
    call ext_colour
.r: pop ax
    ret
ext_e_fsrect:                   ; EXT_FSRECT: wm_fs_setrect's arm, UNGATED.
    call ext_one                ; CF = 1: one display, and the caller writes
    jb ext_e_strads.r            ; the primary's rect itself (a bare retf)
    push ax
    push si
    push di
    push es
    call ext_wctx               ; DI = the record of the display it is on
    lea si, [di+VID_CTX_VX]     ; the record's VX, VY...
    lea di, [bx+W_X]            ; ...into W_X, W_Y
    push ds
    pop es
    cld
    movsw
    movsw
    sub si, VID_CTX_VX+4-VID_CTX_CW
    movsw                       ; ...and its CW, CH into W_W, W_H
    movsw
    pop es
    ; --- ...AND WHAT IT LEFT ON THE OTHER CARD (SPEC.md 39.17.1.1) ---------
    ; A window that went fullscreen from a straddle leaves its part on the
    ; display that does NOT take the screen, and nothing else repaints it:
    ; wm_fullscreen raises the new rect, which is wholly on THIS display. So
    ; the saved rect (wm_fs_save, shadow included), cut to the other display,
    ; is damaged here - never the part on this one, which the raise draws
    ; whole and a damage pass there would draw twice. AL is still ext_wctx's
    ; display: lea and movsw write no AX.
    push bx
    push cx
    push dx
    xor al, 1                   ; the OTHER display (two at most)
    EXK vid_ctx_rect            ; AX..DX = its inclusive rect
    mov si, wm_fs_save          ; {x, y, w, h}, wm_bank4's order
    cmp ax, [si]
    jge .x1
    mov ax, [si]
.x1:
    mov di, [si]
    add di, [si+4]              ; x + w: the shadow's column
    cmp cx, di
    jle .x2
    mov cx, di
.x2:
    cmp bx, [si+2]
    jge .y1
    mov bx, [si+2]
.y1:
    mov di, [si+2]
    add di, [si+6]              ; y + h: the shadow's row
    cmp dx, di
    jle .y2
    mov dx, di
.y2:
    cmp ax, cx
    jg .nodmg                   ; nothing of it was on the other display
    cmp bx, dx
    jg .nodmg
    EXK wm_paint_dmg            ; the caller holds the gfx lock (11.2)
.nodmg:
    pop dx
    pop cx
    pop bx
    pop di
    pop si
    pop ax
    clc
    retf
; ext_e_dead - EXT_DEAD, what was ui.inc's ui_drag_dead: pull a dragged
; window's origin out of the DEAD ZONE (SPEC.md 39.16.1). In: BX = the window,
; W_X/W_Y just written by ui_drag's clamps; every register kept.
;
; The two clamps are per-AXIS, and the virtual desktop is a union (SPEC.md
; 39.2.1) - so between two displays of different heights they can agree on a
; point no display covers, and a title bar dropped there is one nobody can grab
; back. It is mou_clamp's problem one layer up, and it takes the same two
; routines. INTO THE POINTER'S DISPLAY, because during a drag the title bar is
; under the hand and [cur_disp] is where the hand is - and 39.15.4 guarantees
; the pointer itself is inside a display. UNGATED: the image stays mounted
; over a collapsed desktop, hence its own test (ext_one).
;
; TWO POINTS, THE TITLE BAR'S LAST ROW FIRST (SPEC.md 39.16.1.1): ui_drag's y
; bound is the union's bounding box now, so the bar can be dropped with its
; origin on a display and its bottom rows past that display's end - beside a
; taller display in a Right layout. Such a bar's last row is clamped into the
; pointer's display and the origin lifted TITLE_H - 1 above it; then the
; origin is asked as it always was. DX is the row offset, 17 then 0 - both
; callees keep it.
ext_e_dead:
    call ext_one
    jb .out                     ; one display: no dead zone
    push ax
    push bx
    push cx
    push dx
    push si
    mov si, bx                  ; SI, because vid_disp_find wants BX = y and
    mov dx, [si+W_TITLEH]
    dec dx
.pt:
    mov ax, [si+W_X]
    mov bx, [si+W_Y]
    add bx, dx
    EXK vid_disp_find
    jnc .next                   ; on a display already: nothing to correct
    mov cl, [cur_disp]
    EXK vid_pt_clamp
    sub bx, dx
    mov [si+W_X], ax
    mov [si+W_Y], bx
.next:
    or dx, dx
    jz .done
    xor dx, dx                  ; then check the top edge
    jmp short .pt
.done:
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
.out:
    retf

; ext_e_phase - EXT_PHASE, ui_drag_phase's second-display arm (ui.inc): the
; phased drop is asked whether a card holds it, and a NO undoes the phase.
; In: AX = the phased W_X (just stored), CX = the x the clamps left, SI = the
; window. Every register kept but that one word of the record.
ext_e_phase:
    call ext_one
    jb .out                     ; one display: the interval argument is whole
    push bx
    mov bx, [si + W_Y]
    EXK vid_disp_find           ; (preserves CX, the bank)
    jnc .ok
    mov [si + W_X], cx          ; the drop stands where the clamps left it
.ok:
    pop bx
.out:
    retf

ext_e_ylow:                     ; EXT_YLOW: ui_ylow's arm, behind its caller's
    push ax                     ; gate - ui_drag's release, the drag path
    push bx
    mov ax, [ui_curx]           ; the drag's PROPOSED x, not W_X
    mov bx, MBAR_H              ; any row the primary's band contains, so a
                                ; point on display 0 resolves to it
    EXK vid_disp_of
    or al, al
    jz .done                    ; display 0 keeps the chrome's floor, which
                                ; the caller loaded into SI. Anything else is
                                ; display 1, there being two at most (below)
    mov si, [vid_ctx + VID_CTX_SZ + VID_CTX_VY]
.done:
    pop bx
    pop ax
    retf

; ==== the fsx bracket (SPEC.md 39.18), from fsx.inc ========================
; ext_e_fsx - EXT_FSX: AH = EXTF_*, fsx.inc's five. The bracket's three read
; no flags and are no-ops on one display; the two queries are UNGATED and
; answer mod_gone's way there. ENTER is a far proc of its own, reached by the
; jcc straight from here; LEAVE and UNBLANK share the one test that makes
; them no-ops ([fsx_vndisp] <= 1: no bracket collapsed two displays) and the
; AX they bank, so LEAVE's body is in line below and UNBLANK's is entered
; with AX already pushed.
;
; vid_fsx_leave - the desktop's geometry back (SPEC.md 39.18)
; in:       nothing
; out:      the union, the primary's chrome, the records unchanged
; clobbers: flags
;
; The records were never written inside the bracket, so this is vid_apply on
; the desktop's own adapter plus 39.16's union - and NOT an unblank, which
; owes the repaint first (39.18.1).
; -----------------------------------------------------------------------------
ext_e_fsx:
    cmp ah, EXTF_LEAVE
    jb vid_fsx_enter
    cmp ah, EXTF_KIND
    jae .query
    cmp byte [fsx_vndisp], 1    ; LEAVE and UNBLANK: nothing to undo unless a
    jbe .r                      ; bracket collapsed two displays
    push ax
    cmp ah, EXTF_LEAVE
    jne vid_fsx_unblank         ; (AX banked: its pop is there)
    push bx                     ; --- vid_fsx_leave ---
    push cx
    push di
    push word [mouse_y]         ; where the pointer IS - local to the bracket's
    push word [mouse_x]         ; display, which sat at the virtual origin -
                                ; because vid_apply homes it to the PRIMARY's
                                ; centre (K8, SPEC.md 39.18.4)
    mov al, [fsx_vkind]
    call ext_kapply_eq          ; 40:10 BACK TO THE PRIMARY'S KIND, because a
                                ; bracket on a COLOUR second display left it
                                ; saying colour: vid_text's own arm flips it so
                                ; that the ROM's mode set - and SPEC.md 96.33's
                                ; teletype under it - reach the card the app is
                                ; on (SPEC.md 39.19.4.1). ext_extend_b is this
                                ; same three-call pattern for the same reason,
                                ; and leaving the flag is what SPEC.md 39.20's
                                ; Restart then reads
    call ext_two                ; [fsx_vndisp] > 1 is 2, two at most
    EXK dock_band               ; ...and the strip where the user put it (30.5)
    mov al, [fsx_vdisp]         ; ...and the pointer back where it was ON THE
    mov cl, al                  ; CARD IT WAS ON: its local point plus that
    call ext_ctx_ptr            ; display's origin (DI; AX kept)
    pop ax
    add ax, [di+VID_CTX_VX]
    pop bx
    add bx, [di+VID_CTX_VY]
    call ext_mput
    pop di
    pop cx
    pop bx
    pop ax
.r: retf

.query:
    call ext_one                ; ...both queries: one display keeps BL/DL,
    jb .r                       ; the caller's [vid_kind]
    push ax
    cmp ah, EXTF_KIND
    jne .caps
    mov al, [fsx_wdisp]         ; EXTF_KIND: BL = the bracket display's kind
    call ext_kind_of
    mov bl, al
    pop ax
    retf

; EXTF_CAPS - fsx_caps' second-display half (SPEC.md 53.8, 39.18.2)
; in:  BX = the window to ask ABOUT, or 0 for the frontmost; DL = [vid_kind]
; out: DL = the kind of the display that window is on; everything else kept
;
; ONE DISPLAY covers a mode-setting bracket too, which is what collapsed the
; machine (39.18.3) and moved [vid_kind] to the bracket's own card - so there
; is no second test for that, and a SAME-MODE bracket, which does not
; collapse, correctly falls through and answers about the window it was
; handed. BX = 0 is an entry proc, or a caller that has no window: the
; frontmost, and the primary if nothing is visible at all.
.caps:
    push bx
    or bx, bx
    jnz .win
    KDOOR wm_top                ; OSAPI_WM_TOP's own cell is the door: the
    or bx, bx                   ; same five bytes as an EXK and no exk_go
    jz .notop
.win:
    mov al, bl                  ; BX = 1..15 IS A DISPLAY, BX-1 (SPEC.md
    dec ax                      ; 53.1.2): fsx_caps has already refused one
    or bh, bh                   ; past [vid_ndisp], and no window pointer is
    jz .kind                    ; below 256 (fsx_caps' own test)
                                ; (NOT ext_wctx: that needs DI banked
    EXK wm_disp_of              ; round it, and this is the one entry a
.kind:
    call ext_kind_of            ; WORKER reaches - four bytes deeper on its
    mov dl, al                  ; slice for two bytes of image. The CENTRE,
                                ; then the origin, then the primary (SPEC.md
                                ; 39.17) - so a straddling window belongs to
                                ; the display holding more of it, the same
.notop:                         ; rule both fullscreens and wm_zoom ask
    pop bx
    pop ax
    retf

; -----------------------------------------------------------------------------
; vid_fsx_unblank - the dark monitor back, AFTER the repaint (SPEC.md 39.18.1)
; in:       nothing; ENTERED FROM ext_e_fsx with AX pushed and [fsx_vndisp]
;           already known to be 2
; out:      every card lit again; [fsx_vndisp] spent
; clobbers: flags
;
; AFTER wm_paint_all AND NOT BEFORE IT. Blanking gates the video SIGNAL and
; not memory, so a blanked card's framebuffer still holds the desktop as it
; was when the bracket started - minutes stale, on a monitor the user has not
; been looking at. Unblanking first shows that frame and then paints over it;
; repainting first means the card is only ever shown what is current.
;
; NOT A LOOP: [fsx_vndisp] > 1 is 2 (VID_NDISP_MAX, the %if below), so the
; one card that is not the bracket's is display ([fsx_vdisp] xor 1).
; -----------------------------------------------------------------------------
vid_fsx_unblank:                ; (no DI: ext_kind_of banks it and the blank
    dec byte [fsx_vndisp]       ; 2 -> 1, one-shot: a bracket that set no mode and a
    call ext_okind              ; second restore must not write these ports
    EXK vid_unblank_kind        ; pair never names it)
    mov ah, 0                   ; (AL kept) ...and SR01's screen-off bit down
    call ext_seqblank
    pop ax
    retf

; ext_seqblank - A VGA RUNNING AS THE CGA (BIOS mode 6, SPEC.md 39.18.5)
; in:       AL = the other display's kind, AH = 20h dark / 0 lit
; out:      -; every register preserved, flags clobbered
;
; vid_bk darks a CGA through 3D8h, and a VGA ignores 3D8h: on a VGA + Hercules
; machine whose VGA is the CGA (mode 6), a Hercules bracket left that monitor
; showing a frozen desktop (the audit's D3). The VGA's own screen-off is the
; Sequencer's Clocking Mode bit 5, and only the VGA has it - an EGA's SR01 bit
; 5 is something else - so the test is the machine's VGA bit, not the kind.
; Index and data under one cli: the cursor's planar paths write 3C4h too.
ext_seqblank:
    cmp al, VID_CGA
    jne .r
    test byte [vid_avail], VID_A_VGA
    jz .r
    push ax
    push dx
    pushf
    cli
    mov dx, 0x3C4
    mov al, 1                   ; SR01, Clocking Mode
    out dx, al
    inc dx
    in al, dx
    and al, 0xDF
    or al, ah
    out dx, al
    popf
    pop dx
    pop ax
.r: ret

; -----------------------------------------------------------------------------
; vid_fsx_enter - one display, and the other dark (SPEC.md 39.18)
;
; in:       AL = the display the bracket runs on
; out:      the machine describes itself as having ONE display, that one, at
;           the virtual origin; the other card is blanked
; clobbers: flags
;
; INSIDE A BRACKET THE MACHINE IS SINGLE-DISPLAY AGAIN, and that is the whole
; design: every SPEC.md 53 contract - fsx_mode, the FSI block, fsx_wait,
; FSXF_KEEPWORKER, FSXF_FASTTICK - is then exactly what it is today, and no
; fsx app needs a line.
;
; [vid_kind] MOVES TO THAT DISPLAY'S ADAPTER, which is what makes it work
; rather than merely look right: fsx_caps, fsx_mode and vid_setmode all read
; it, and vid_apply then republishes the live block, the desktop words and
; 39.16's chrome extent from vid_tab - one call, no second opinion.
;
; The other is BLANKED because nothing can maintain it: the kernel does not
; run inside the bracket (53.1), so what a live card would show is a frozen
; desktop. 39.11.4's argument, unchanged. Two displays at most, so "every card
; but the bracket's" is display (AL xor 1) and no loop.
; -----------------------------------------------------------------------------
vid_fsx_enter:
    call ext_one
    jb .out                     ; one display: nothing here applies
    push ax                     ; (no DI, as vid_fsx_unblank)
    mov [fsx_vdisp], al         ; [fsx_vdisp] = AL, and in ONE word store
    mov ah, 2                   ; [fsx_vkind] = the DESKTOP's adapter, to come
    mov al, [vid_kind]          ; back to, and [fsx_vndisp] = 2 = [vid_ndisp]:
    mov [fsx_vkind], ax         ; more than one, and two at most

    call ext_okind              ; ...dark the card that is not the bracket's
    EXK vid_blank_kind
    mov ah, 20h                 ; (AL kept: vid_bk banks it) - and a VGA
    call ext_seqblank           ; running as the CGA through SR01 (D3)

    mov al, [fsx_vdisp]
    call ext_kind_of            ; ...and become that one: the live block, the
    call ext_kapply             ; desktop words and the chrome, all of it that
                                ; display's
    xor ax, ax                  ; consistent with the lie: at the virtual
    mov [vid_ox], ax            ; origin, one display, display 0 current (the
    mov [vid_oy], ax            ; pair is one word, vidsel.inc's %error)
    inc ax
    mov [vid_ndisp], ax
    pop ax
.out:
    retf

; ext_mput - the pointer to VIRTUAL (AX, BX), clamped into display CL, and
; [cur_disp] = CL (SPEC.md 39.18.4, the audit's K8). vid_apply homes the
; pointer to the primary's centre and says display 0; this puts it back after
; one, as one store pair under cli the ISR cannot split. [cur_shchk] is
; vid_apply's already. Clobbers AX, BX, flags.
ext_mput:
    push cx
    EXK vid_pt_clamp            ; AX/BX inside display CL (spends CX)
    pop cx
    pushf
    cli
    mov [mouse_x], ax
    mov [mouse_y], bx
    mov [cur_disp], cl
    popf
    ret

; ==== which display, from wm.inc, fsx.inc and vidsel.inc ===================
%if VID_NDISP_MAX != 2
  %error "ext_e_display names display 1's record in line: one secondary"
%endif
%if fsx_vndisp - fsx_vkind != 1
  %error "vid_fsx_enter banks [fsx_vkind] and [fsx_vndisp] in ONE word store"
%endif
; -----------------------------------------------------------------------------
; ext_kind_of - AL = the adapter kind of display AL (vid_kind_of's near copy)
; ext_ctx_ptr - DI = the record of display AL (vid_ctx_ptr's), AX and DX kept
; in:       AL = display index, 0 or 1
; clobbers: flags; ext_kind_of banks DI, as vid_kind_of does
;
; NEAR COPIES of two kernel routines rather than far hops to them: each is a
; pointer walk shorter than the frame a hop builds, with seventeen sites here
; between them, and the copy is what keeps OSAPI_WM_DISPLAY's path (EXT_DISPLAY
; -> wm_disp_now -> wm_strads, wm_disp_rest) free of a far frame per display.
; -----------------------------------------------------------------------------
; ext_colour - CF = 1 when kind AL draws colour (VGA, EGA, VESA - not HERC,
; CGA or MCGA's one-bit mode 11h); clobbers AL
ext_colour:
    cmp al, VID_VGA
    stc                         ; (writes CF alone: ZF is the compare's)
    je .r
    sub al, VID_EGA             ; EGA and VESA are the two kinds after CGA
    cmp al, VID_VESA - VID_EGA + 1
.r: ret

; ext_one - CF = 1 when there is ONE display ([vid_ndisp] < 2); every register
; kept. The test the entries open with, at two bytes a site less than the
; compare it stands for; wm_strads, on OSAPI_WM_DISPLAY's path, keeps its own.
ext_one:
    cmp byte [vid_ndisp], 2
    ret

; ext_okind - AL = the kind of the display that is NOT the bracket's
; ([fsx_vdisp] xor 1, two displays at most): vid_fsx_enter's blank and
; vid_fsx_unblank's unblank, falling into ext_kind_of
ext_okind:
    mov al, [fsx_vdisp]
    xor al, 1
ext_kind_of:
    push di
    call ext_ctx_ptr
    mov al, [di+VID_CTX_KIND]
    pop di
    ret
; ext_wctx - DI = the record of the display window BX is on, and AL = that
; display (wm_disp_of, then ext_ctx_ptr fallen into); clobbers AX and flags
ext_wctx:
    EXK wm_disp_of
ext_ctx_ptr:
    mov di, vid_ctx             ; two displays (the %if above): the index is
    or al, al                   ; 0 or 1, so the multiply is a branch
    jz .out
    add di, VID_CTX_SZ
.out:
    ret

; ext_org_disp - AL = the display window BX's ORIGIN is on (vid_disp_of of
; W_X, W_Y), and ZF = 1 when that is the primary; every other register
; preserved. The question wm_fit_box, wm_sf_lim and wm_disp_now's
; one-display arm all ask.
ext_org_disp:
    push bx
    mov ax, [bx+W_X]
    mov bx, [bx+W_Y]
    EXK vid_disp_of             ; (an EXK and not the door: rd_tab's word went,
    pop bx                      ; kernel size pass 21, -2 resident)
    or al, al
    ret

; -----------------------------------------------------------------------------
; wm_disp_span - that display's standard-state box (SPEC.md 39.17.2)
; in:       BX = the window; AX/CX/SI/DX = the primary's (x0, width, y0,
;           band height), already loaded
; out:      AX = x0, CX = width, SI = y0, DX = band height (one pixel short,
;           wm_fit's drop-shadow rule)
; clobbers: AX, CX, SI, DX, flags
;
; CF = 1 IN IS wm_zoom (SPEC.md 39.17.2.1), and WIN95.DRV's title paint - the
; other caller - enters with CF = 0. With BX = a window it ARMS the zoom's
; latch before answering; with BX = 0 it SPENDS it and answers nothing.
; -----------------------------------------------------------------------------
wm_disp_span:                   ; (far: EXT_SPAN is its only caller)
    jnc .span
    or bx, bx
    jz ext_zoff                 ; the zoom is over (a jump: it ends in retf)
    call ext_zarm
.span:
    call ext_one
    jb .out                     ; one display: the caller's numbers stand
    push di
    call ext_wctx
    or al, al                   ; (the movs leave the flags for the jz)
    mov ax, [di+VID_CTX_VX]
    mov cx, [di+VID_CTX_CW]
    jz .prim                    ; the PRIMARY keeps the caller's band: bar to
                                ; dock, which its context record cannot know
    mov si, [di+VID_CTX_VY]     ; a secondary has no bar and no dock, so its
    mov dx, [di+VID_CTX_CH]     ; whole height is desktop - wm_fit_box's own
    dec dx                      ; rule (SPEC.md 39.16.1), one short like it
.prim:
    pop di
.out:
    retf

;  ext_zarm - a ZOOM decides its display once (SPEC.md 39.17.2.1)
; in:       BX = the window; out: nothing; every register preserved
;
; The display the window is MOSTLY on - wm_disp_of, the centre - is where it
; is going: the owner's rule, "which screen do I maximize on? The one I am
; more on". Latched in 39.16.4.2's two cells, so the negotiator wm_zoom asks
; next and the 11.98 handler told here both hear THAT display from
; OSAPI_WM_DISPLAY rather than the restrictive one the straddle it is leaving
; was sized for. A change of kind is told here, before the ask and the paint.
ext_zarm:
    call ext_one
    jb .r                       ; one display (a collapsed desktop): no latch
    push ax
    EXK wm_disp_of              ; AL = the centre's display
    call ext_lfset
    call ext_kind_of            ; (the target's kind: never a straddle's)
    call ext_knote              ; ...its kind against the one last sized for
    pop ax
.r: ret

; ext_lfset - arm wm_disp_now's memo: AL = the display, BX = the window. The
; one CSDO run ext_zarm and ui_drag_size both spelt (kern_mega size pass 3)
ext_lfset:
    CSDO_ON
    mov [CSEG wm_lf_disp], al
    mov [CSEG wm_lf_win], bx
    CSDO_OFF
    ret

; ext_zoff - EXT_SPAN, BX = 0, CF = 1: the zoom is over. Spend the latch, then
; ask the window's kind afresh - the user state a restore put back may
; straddle, and then it is the restrictive display's again - and tell it if
; that changed. FAR (EXT_SPAN's frame), and every register preserved.
ext_zoff:
    push bx
    CSDO_ON
    xor bx, bx
    xchg bx, [CSEG wm_lf_win]   ; BX = the zoomed window, the latch spent
    CSDO_OFF
    or bx, bx
    jz .r                       ; nothing armed (the restore spent it already)
    push ax
    call wm_disp_now            ; the geometry now: a restore may straddle
    call ext_kind_of
    call ext_sbit
    call ext_knote
    pop ax
.r: pop bx
    retf

; ext_sbit - AL |= 80h when window BX straddles (W_PKIND's straddle bit,
; SPEC.md 39.16.3.6); every other register and nothing else preserved
ext_sbit:
    call wm_strads
    jc .r
    or al, 80h
.r: ret

; ext_knote - is AL (a kind, bit 7 a straddle) not what window BX was last
; sized for? Then bank it and tell the 11.98 handler (ui_drag_size's
; .snapped, for a window whose box a zoom moved rather than a drag).
; Clobbers AL and the flags.
ext_knote:
    cmp al, [bx+W_PKIND]
    je .r
    EXK wm_kind_bank            ; (the kind wm_disp_now names: AL's own)
    and al, 80h
    or [bx+W_PKIND], al
    WM_SZNOTE EXK
.r: ret

; (vid_disp_desk - EXT_DESK, every display but the primary's ground, whole -
; stood here. Its one caller was the layered wm_paint_all, and the damage pass
; that replaced it dithers each display's own band through wm_dmg_bands
; (SPEC.md 39.16.2.1, 11.91.7), so slot 10 is retired: see the table above.)

; ==== the drop, the landing and the straddle (SPEC.md 11.100.3/.4, 39.16.3) ==
; -----------------------------------------------------------------------------
; ui_drag_size - EXT_LAND: what size should a dropped window have, and has the
;                adapter under it changed? (SPEC.md 11.100.3/.4, 39.16.3.3)
; in:       BX = the window, W_X/W_Y already clamped to where it was dropped
; out:      CF = 0 if W_X, W_Y, W_W or W_H changed OR THE ADAPTER KIND UNDER
;           THE WINDOW DID (SPEC.md 11.96.12: the drag cache's pixels were
;           drawn for the other card), CF = 1 if none did - the
;           INVERSE of the natural sense, so that mod_gone's CF = 1 reads as
;           "not moved" and ui_drag's `cmc` after the EXTCALL turns it back.
;           Every register preserved. (Far: EXT_LAND is its only caller.)
;
; It is what was wm_land_fit (with wm_apply_size_wh and wm_land_snap) inside
; the comparison ui_drag_size made round it, in one body: the four words the
; answer compares against are on the stack, so every register is free.
;
; TWO THINGS, and they are for the two halves of the tree. Every window gets
; 11.100.3: the size it WANTS comes back out of the natural bank, so the clamps
; below re-derive from that rather than from whatever the last drag's clamp
; left behind - which is what makes a walk across the seam and home again
; reversible instead of costing sixty rows a trip.
;
; A window WITHOUT a grow box also gets 11.100.4: landing wholly on a display of
; a different adapter takes its own declared size for that adapter. One WITH a
; grow box does not, and that is the rule rather than an optimisation - its
; size is one the user chose, and a user outranks an application.
;
; **THE RULE IS ABOUT ADAPTER IDENTITY AND NOT ABOUT GEOMETRY**, which is the
; whole of docs/plans/completed/WINDOW-SIZING-PLAN.md 12 and the correction of
; everything above it. What a window wants is not "a size that fits the box the
; drag left me in" but "my size for adapter kind Y, and I am standing on
; adapter kind Y" - so the TRIGGER is a change of kind and nothing else. A move
; within one adapter changes no size at all, however far it goes and however
; much of the frame ends up past the bottom of the screen.
;
; Three separate mechanisms used to share this job and each produced its own
; defect. ui_drag restored the NATURAL BANK on every release, so a drag from
; one place to another inside the CGA handed the window its HERCULES size; the
; straddle cut geometrically to the rows both displays have, which is an
; arbitrary number rather than a designed one and turned Missile Command into
; a letterbox; and a landing wholly on the short display was clamped by
; nothing at all, and then (11's withdrawn 3.6) by a rule derived from the
; union's BOUNDING BOX, which reads rows no display has as a hole in the
; desktop.
;
; wm_kind_now's answer decides - including the straddle, where it is the MORE
; RESTRICTIVE of the two displays, which is what makes a Hercules-to-CGA round
; trip exactly two resizes instead of four: one entering the straddle and one
; leaving it on the far side. The straddle test is why this is not simply
; "the kind changed": a frame still over both cards belongs to 39.16.3, and a
; preference applied there would be cut by it in the same breath.
;
; THE SNAP AND THE HANG ARE THE SAME MECHANISM SEEN FROM TWO SIDES (12.4). A
; window whose floor beats the room has its origin moved up until the frame
; ends on the last row the display has - because a user cannot SEE a window's
; floor while dragging it, so a placement that floors out crossing a seam was
; never an informed one. A move within one adapter never reaches here, so it
; hangs, and that is informed.
;
; AND A KERNEL-INITIATED RESIZE ALWAYS ASKS (SPEC.md 11.1). wm_ask_size is put
; the size this arrives at and answers with the one the window will accept -
; per axis, so a shrink that would lose columns and not rows still gets its
; rows - and a REFUSAL means the window keeps its size and HANGS rather than
; being cropped. apps/paint is the consumer and it answers out of its own
; canvas state rather than the record, which is why the ask can follow the
; write instead of having to precede it.
; -----------------------------------------------------------------------------
ui_drag_size:
    call ext_one                ; one display - mod_gone's case, or this image
    jb wm_disp_span.out         ; over a collapsed desktop: a drag can never
                                ; change a kind, and CF = 1 is "not moved" -
                                ; a bare `retf`, the one in the byte above
                                ; (driver size pass 2: ext_e_strads' was out
                                ; of a short jump's reach)
    push ax
    push cx
    push dx
    push si
    push di
    push word [bx+W_H]          ; what it had, so the answer is a comparison
    push word [bx+W_W]          ; rather than a promise - the ORIGIN too,
    push word [bx+W_Y]          ; because the snap below can move a window
    push word [bx+W_X]          ; that kept its size
    call wm_disp_now            ; **THE DISPLAY IS DECIDED ONCE, HERE** (SPEC.md
    call ext_lfset              ; 39.16.4.2). Armed before the first question is
                                ; asked and spent at .fin, so the resize this
                                ; routine applies cannot change the answer under
                                ; the steps that follow it
    call ext_kind_of            ; the kind it stands on now (wm_kind_now's own
    call ext_sbit               ; answer, the latch being armed), BIT 7 SET
    cmp al, [bx+W_PKIND]        ; WHILE IT STRADDLES (SPEC.md 39.16.3.6),
    je .fin                     ; against the kind it was last SIZED for - so
                                ; entering a straddle and leaving one are each
                                ; a change even when the kind is not: a
                                ; straddle is capped on its free axis, and
                                ; the landing after one gives the size back
    push ax                     ; (the bit, for .snapped)
    test al, 80h
    jz .land
    call wm_strad_fit           ; ...across the seam: the constrained axis
    jmp short .ask              ; clamped, and the free one never larger than
                                ; the smaller display - never wm_fit's x
                                ; clamp, which would yank the frame wholly
                                ; onto one display and undo the drag

    ; --- landed on one display: the size half of wm_apply_size -------------
    ; wm_apply_size restores the natural rect WHOLE, which is right when the
    ; screen changed under a window nobody has touched and wrong the moment a
    ; hand is on it: the origin is the user's and only the size is in
    ; question. The third row of 12.5's table is here rather than in wm_fit -
    ; a window that is not sizable and has published nothing for this adapter
    ; is left ALONE, because the kernel cannot see a layout and shortening a
    ; fixed one buys nothing and costs a rect nothing will repaint (39.16.3.1)
.land:
    call ext_wants              ; the size it ASKED for, not what a clamp left,
    jnc .fit                    ; or the one it published for this adapter
    call wm_reflows
    jnc .ask
.fit:
    EXK wm_fit
.ask:
    mov cx, [bx+W_W]
    mov dx, [bx+W_H]
    EXK wm_ask_size             ; the window's own veto (SPEC.md 11.1)
    mov [bx+W_W], cx
    mov [bx+W_H], dx

    ; --- ...and the origin follows whatever it ended up with ---------------
    ; The floor outranks the box (11.100.2), so a window whose minimum is
    ; taller than the room left below the pointer cannot honour both - and
    ; this is the half that keeps it whole: pos = min(pos, limit - size),
    ; floored at the near edge of the band. A frame too big for the band at
    ; all lands at the near edge and hangs from there, which is the best
    ; available answer for a window that REFUSED to shrink (apps/paint with a
    ; picture in it): nothing is cropped and as much of it as the display has
    ; is on screen. The limit is the nearer of the two far edges while the
    ; frame straddles and the landing display's own otherwise (wm_sf_lim);
    ; wm_fit already did this once with the pre-ask size, and it is done again
    ; because the ask may have given the size back. ui_ylow answers the same
    ; question and may not be used: it reads the DRAG's proposed x, which is
    ; meaningless on the ui_grow path.
    mov ax, [vid_band_x0]       ; the NEAR edges of the display it is on -
    mov si, MBAR_H              ; the primary's band, unless wm_fit_box says
    BLOBCALL wm_fit_box         ; the origin is on the other card, whose own
                                ; vx/vy they are then (39.16.2). BLOBCALL is
                                ; `push cs` + a near call - the far frame its
                                ; RETF wants, in the spelling os88ovlchk reads
    mov cx, si                  ; (the y0, across the limit)
    call wm_sf_lim              ; DL = the axis, SI = one past the last row
                                ; (column) available, DI = the record moved
                                ; on to the y words for the y axis (W_Y =
    jz .sx                      ; W_X+2, W_H = W_W+2), and AX = that axis's
    mov ax, cx                  ; near edge
.sx:
    mov cx, si
    sub cx, [di+W_W]
    cmp [di+W_X], cx
    jle .sfl
    mov [di+W_X], cx            ; may go NEGATIVE for a frame bigger than the
.sfl:                           ; band, and the floor below takes it straight
    cmp [di+W_X], ax            ; back - which is the REFUSAL case landing at
    jge .snapped                ; the near edge and hanging from there
    mov [di+W_X], ax
.snapped:
    EXK wm_kind_bank
    pop ax                      ; ...and the straddle's bit beside the kind
    and al, 80h
    jz .sg                      ; (an OR of 0 is no change)
    call ext_sgrid              ; ...and a straddler's content back onto the
    or [bx+W_PKIND], al         ; byte grid (SPEC.md 39.16.3.7), which no
.sg:                            ; kernel snap gives it: wm_snap_ax refuses
                                ; a frame past its own display's edge
    WM_SZNOTE EXK               ; TOLD EVEN IF THE BOX DID NOT MOVE: the ADAPTER
                                ; did, and half the tree caches facts about it
                                ; (SPEC.md 11.98). wm_refit has always done this
                                ; and the drag path never did. IT IS INSIDE THE
                                ; LATCH: the handler asks OSAPI_WM_DISPLAY and
                                ; has to be told the card the kernel just sized
                                ; it for, not the one its new frame sits on
    push bp                     ; ...AND IT IS A CHANGE even when no word of
    mov bp, sp                  ; the frame moved (SPEC.md 11.96.12): the
    not word [bp+2]             ; banked W_X below is made to disagree, so the
    pop bp                      ; answer is "moved" and ui_drag takes no drag
                                ; cache - whose pixels were drawn for the card
                                ; the window LEFT (a CGA's buttons have 2px
                                ; sides, every other card's 1px), and replayed
                                ; they stay until something else repaints
.fin:
    xor ax, ax                  ; ...and 0 is no window, wm_wins starting well
    CSDO mov [CSEG wm_lf_win], ax ; above it
    push es                     ; ZF = 1 exactly when all four words are what
    push ss                     ; they were: the four on the stack (X lowest,
    pop es                      ; the record's own order) against the record
    mov di, sp
    cld                         ; BEFORE the scasw, which steps DI by DF too
    scasw                       ; (DI past the ES just banked; AX = 0 is not
    lea si, [bx+W_X]            ; read for anything)
    mov cx, 4
    repe cmpsw
    pop es
    pop cx                      ; the four words, spent (pop touches no flag)
    pop cx
    pop cx
    pop cx
    pop di
    pop si
    pop dx
    pop cx
    pop ax
    stc                         ; CF = 1: NOT moved
    jz .r
    clc
.r: retf

; -----------------------------------------------------------------------------
; wm_sf_axis - DL = 1 the displays tile SIDE BY SIDE (y is what has to come
;              in), 0 STACKED (x does)
; out:      DL; every other register preserved
; clobbers: DL, flags
;
; Side by side (39.19.2's Right) they are contiguous in x and overlap in y - so
; spanning x is the whole point of extending and must stay free, while y is
; what has to come in. Stacked (Below) it is the other way round. The test is
; geometric rather than a read of [vid_dlay]: display 0 is at the virtual
; origin by construction, and ext_extend_b - the only writer of display 1's
; VX/VY - puts display 1 at VX = 0 exactly when it is Below (and at VY =
; display 0's height, which is what this compared until it compared VX with
; one instruction instead of three).
; -----------------------------------------------------------------------------
wm_sf_axis:
    cmp word [vid_ctx + VID_CTX_SZ + VID_CTX_VX], 1
    sbb dl, dl                  ; DL = -1 Below (VX = 0), 0 Right...
    inc dl                      ; ...so 0 Below and 1 Right
    ret

; -----------------------------------------------------------------------------
; wm_sf_lim - SI = one past the last row (column) BOTH displays have
; in:       BX = the window
; out:      SI; DL = the axis (it calls wm_sf_axis itself, which both its
;           callers wanted first); DI = the window's record, moved on two
;           bytes for the y axis (W_Y = W_X+2, W_H = W_W+2), and ZF = 1 for
;           the x axis - the pointer and the test BOTH callers made next;
;           every other register preserved
; clobbers: SI, DL, DI, flags
;
; The nearer of the two far edges while the frame straddles, and the display
; the window is ON otherwise - so this one routine bounds a straddle and a
; landing alike. A record's far edge is VX + CW, or VY + CH for the y axis -
; and VY = VX+2, CH = CW+2, so DI is moved on two bytes and one pair of
; instructions reads either.
; -----------------------------------------------------------------------------
%if VID_CTX_VY != VID_CTX_VX+2 || VID_CTX_CH != VID_CTX_CW+2
  %error "wm_sf_lim reads a record's y words two bytes past its x words"
%endif
wm_sf_lim:
    call wm_sf_axis             ; DL = the axis
    push ax
    mov di, vid_ctx
    or dl, dl
    jz .ax
    inc di
    inc di
.ax:
    mov ax, [di+VID_CTX_SZ+VID_CTX_VX] ; the nearer of the two far edges, if
    add ax, [di+VID_CTX_SZ+VID_CTX_CW] ; it straddles (wm_strads keeps AX)
    call wm_strads
    jnc .edge
    call ext_org_disp           ; not straddling: the display its origin is on
    jz .one
    add di, VID_CTX_SZ
.one:
    mov ax, -1                  ; ...and nothing to be nearer than
.edge:
    mov si, [di+VID_CTX_VX]
    add si, [di+VID_CTX_CW]
    cmp ax, si
    jae .out
    mov si, ax
.out:
    pop ax
    mov di, bx                  ; ...and the record, at that axis's words
    or dl, dl
    jz .r                       ; ZF = 1: x
    inc di                      ; ZF = 0: a record pointer plus two is never
    inc di                      ; zero
.r: ret

; -----------------------------------------------------------------------------
; wm_strads - does this window's frame reach BOTH displays?
; in:       BX = the window
; out:      CF = 0 it straddles, CF = 1 it does not (a one-display machine
;           included); every register preserved
; clobbers: flags
; -----------------------------------------------------------------------------
wm_strads:
    push ax
    push di
    mov di, vid_ctx             ; (a MOV: the cmp below decides the flags)
    cmp byte [vid_ndisp], 2     ; (its own compare and not ext_one: this is
    jb .out                     ; OSAPI_WM_DISPLAY's path. CF = 1: one display
    call wm_sf_reach
    jc .out
    add di, VID_CTX_SZ
    call wm_sf_reach
.out:
    pop di
    pop ax
    ret

; -----------------------------------------------------------------------------
; wm_strad_fit - a window across the seam takes the size for the MORE
;                RESTRICTIVE of the two displays (SPEC.md 39.16.3)
; in:       BX = the window, known to straddle, and changed kind or just begun straddling
; out:      nothing; every register preserved
; clobbers: flags (its two callers set their own CF after it)
;
; WHAT IS WRONG WITH A STRADDLING WINDOW is not the straddle - SPEC.md 39.14's
; split draws one fragment per display and that works. It is that the virtual
; desktop is a UNION and not a rectangle (39.2.1), so beyond the seam the two
; displays stop agreeing about which rows exist: a 720x348 Hercules beside a
; 640x200 CGA leaves rows 220..347 present on the left and absent on the
; right. A window tall enough to use them, dragged until its right-hand edge
; is over the CGA, has its bottom-right corner in the DEAD ZONE - drawn
; nowhere, clickable nowhere, and containing whatever the app put there.
;
; **THE SIZE COMES FROM THE ADAPTER AND THE CLAMP MERELY BOUNDS IT.** This
; routine used to do only the second half, which is why it produced a number
; nobody had designed: the size it arrived at was whatever the geometry left,
; so a game whose playfield IS its rules came out a letterbox. Now the natural
; size or the published preference is taken FIRST, and the clamp is what stops
; the answer reaching into the dead zone.
;
; IT NEVER MOVES THE ORIGIN - ui_drag_size's snap owns that, after the window
; has had its say about the size. "The more restrictive size" is a statement
; about size.
;
; AND IT ONLY SHORTENS A WINDOW THAT WILL LAY ITSELF OUT AGAIN (39.16.3.1).
; The frame is not the pixels: the gfx primitives clip to the SCREEN and not
; to a window (SPEC.md 11.3), so a fixed layout drawn against remembered
; offsets puts exactly the same pixels on the glass whatever this writes into
; W_H - the rows below the shortened frame are still drawn, they are simply no
; longer inside anything the window manager thinks the window owns. So the
; shrink buys nothing at all there and costs a rect nothing will ever repaint.
; wm_reflows is the question, and it is a NARROWER question than it was: an
; 11.98 handler means "tell me when my box moved", not "you may pick any box
; for me" (12.5), so a non-sizable window opts in by PUBLISHING A PREFERENCE
; instead - a promise about three boxes rather than about every box.
;
; ONE CLAMP FOR BOTH AXES: DI is the record, moved on two bytes for y (W_Y =
; W_X+2, W_H = W_W+2), and wm_min_ax reads the axis out of DL itself.
; -----------------------------------------------------------------------------
%if W_Y != W_X+2 || W_H != W_W+2
  %error "ui_drag_size and wm_strad_fit read a record's y words two bytes on"
%endif
wm_strad_fit:
    push ax
    push cx
    push dx
    push si
    push di

    call ext_wants              ; the size it ASKED for, or the one it
%ifndef NOSIZESNAP              ; published for this adapter
    pushf                       ; ...AND BACK ONTO A BYTE BOUNDARY (SPEC.md
    mov ax, [bx+W_W]            ; 39.16.3.4). Both calls above hand back an ASK
    EXK wm_snap_w               ; - a bank holds what the window wanted, never
    mov [bx+W_W], ax            ; a snap - so the width that arrives here is
    popf                        ; 11.94.5-unrounded. Every other path that
%endif                          ; settles a size ends in wm_snap_win; this one
                                ; deliberately does not call wm_fit, which is
                                ; how it inherited the clamp and not the snap
                                ; and landed a straddling Disk window 2px thin.
                                ; BEFORE the clamp, so that a STACKED straddle
                                ; can still narrow x afterwards - rounding up
                                ; after an x clamp hands back dead zone. The
                                ; pushf/popf is wm_pref_now's CF, which the
                                ; jnc below owes
    jnc .clamp
%ifndef STRAD_ALL               ; ...and `make STRAD=all` is the A/B: no test,
    call wm_reflows             ; so every straddling window is shortened,
    jnc .done                   ; which is exactly what 39.16.3.1 reports
%endif                          ; rather than an imitation of it
.clamp:
    call wm_sf_lim              ; DL = the axis that has to come in, SI = one
                                ; past the last row (column) both displays
                                ; have, DI = the record at that axis's words
    mov ax, si                  ; AX = the floor's cap: the limit less the
                                ; TOP OF THE BAND on y rather than less W_Y,
    jz .x                       ; which is what makes it provable - a frame
                                ; that big can only start at the top, and the
                                ; snap floors it there. On x, the limit
    sub ax, MBAR_H
.x:
    mov cx, si                  ; the room from where the window stands...
    sub cx, [di+W_X]
    jg .room
    xor cx, cx
.room:
    cmp [di+W_W], cx
    jbe .fl
    mov [di+W_W], cx
.fl:
    EXK wm_min_ax               ; ...and the floor cannot be cut through
    cmp [di+W_W], ax
    jae .free
    mov [di+W_W], ax

    ; --- THE FREE AXIS TOO (the owner, 2026-11-27; SPEC.md 39.16.3.5) ------
    ; A window cannot draw in two modes at once, so a straddler is sized for
    ; the more restrictive display - on BOTH axes, never larger than the
    ; smaller of the two displays' extents on the axis they tile along. That
    ; is what lets it sit wholly on EITHER display afterwards: a VGA-tall
    ; window left 460 rows tall across a Below seam could never be dragged
    ; wholly onto the 348-row Hercules, so its kind never changed back (K2(b)),
    ; and a 640 frame snapped UP to 642 here could never sit on a 640 display
    ; again (K2(a)). Landing on one display gives the natural size back
    ; (ext_wants, at .land).
.free:
    xor dl, 1                   ; DL = the FREE axis: 0 x (Right), 1 y (Below)
    mov di, bx
    mov ax, [vid_band_xe]       ; the primary's usable extent on it...
    sub ax, [vid_band_x0]
    mov cx, [vid_ctx + VID_CTX_SZ + VID_CTX_CW] ; ...and display 1's
    or dl, dl
    jz .fx
    inc di                      ; (the record's y words, W_H = W_W+2)
    inc di
    mov ax, [vid_dock_y0]       ; one short of the dock, wm_fit's rule
    sub ax, MBAR_H + 1
    mov cx, [vid_ctx + VID_CTX_SZ + VID_CTX_CH]
.fx:
    cmp ax, cx
    jbe .fc
    mov ax, cx                  ; AX = the smaller of the two
.fc:
    cmp [di+W_W], ax
    jbe .done                   ; already fits both: nothing to take
    push ax
    or dl, dl
    jnz .fset                   ; (only x has a byte boundary to keep)
    EXK wm_snap_want
    jnc .fset
    dec ax                      ; ...and DOWN onto one, never up (11.94.5):
    dec ax                      ; a straddler keeps both side borders, so the
    and al, 0F8h                ; content is W - 2, and THAT is rounded
    inc ax
    inc ax
.fset:
    mov [di+W_W], ax
    pop ax
    EXK wm_min_ax               ; the floor still outranks it (11.100.2)
    cmp [di+W_W], ax
    jae .done
    mov [di+W_W], ax
.done:
    pop di
    pop si
    pop dx
    pop cx
    pop ax
    ret

; -----------------------------------------------------------------------------
; ext_sgrid - a STRADDLER's content back onto the byte grid (SPEC.md 39.16.3.7)
; in:       BX = the window, known to straddle, its clamps done
; out:      W_W, then W_X, possibly moved in; every register preserved
; clobbers: flags
;
; SPEC.md 11.94 for the one frame the kernel's snap cannot reach: ui_drag's
; wm_snap_ax tests the right edge of the window's OWN display, which a
; straddler is past by definition, so it is refused - and wm_strad_fit's cap
; then left a 634 frame at x = 320 with its content at 321. The width DOWN
; (content W - 2 to a multiple of 8, not when flush, not under the floor),
; then x LEFT to x + 1 a multiple of 8: both pull the right edge in, so
; neither undoes a clamp above. x = 0..6 is left, as wm_snap_ax leaves a
; frame it cannot place.
; -----------------------------------------------------------------------------
ext_sgrid:
    EXK wm_snap_want
    jnc .r                      ; opted out, or fullscreen
    push ax
    push cx
    push dx
    mov ax, [bx+W_X]
    mov cx, [bx+W_W]
    EXK wm_flush_ck             ; flush (11.95.2): content from column 0,
    jc .out                     ; aligned, and x = 0 has nowhere left to go
    sub cx, 10                  ; content W - 2, less one byte...
    jb .xs                      ; ...under one byte: nothing to round
    and cl, 0F8h
    add cx, 10                  ; ...= ((W - 2) AND -8) + 2
    mov ax, [vid_w]
    xor dl, dl
    EXK wm_min_axd              ; AX = the width's floor (11.100.2)
    cmp cx, ax
    jb .xs                      ; the floor outranks the grid
    mov [bx+W_W], cx
.xs:
    mov ax, [bx+W_X]
    inc ax
    and al, 0F8h
    dec ax
    js .out                     ; x was 0..6
    mov [bx+W_X], ax
.out:
    pop dx
    pop cx
    pop ax
.r: ret

; ext_wants - wm_nat_take_wh then wm_pref_now: the size the window ASKED for,
; or the one it published for the adapter it stands on; CF as wm_pref_now's.
; The pair both the landing and the straddle start from.
ext_wants:
    EXK wm_nat_take_wh
    EXK wm_pref_now
    ret

; -----------------------------------------------------------------------------
; wm_sf_reach - does window BX's frame overlap the display DI describes?
; in:       BX = the window, DI = the display record
; out:      CF = 0 it overlaps, CF = 1 it does not
; clobbers: AX, flags - CX and DX are LIVE in the caller, and AX is the one
;           register each test needs: the window's far edge against the
;           record's near one, then the record's far edge against the
;           window's near one
; -----------------------------------------------------------------------------
wm_sf_reach:
    mov ax, [bx+W_X]
    add ax, [bx+W_W]
    cmp ax, [di+VID_CTX_VX]
    jbe .no                     ; wholly left of it
    mov ax, [di+VID_CTX_VX]
    add ax, [di+VID_CTX_CW]
    cmp [bx+W_X], ax
    jae .no                     ; wholly right of it
    mov ax, [bx+W_Y]
    add ax, [bx+W_H]
    cmp ax, [di+VID_CTX_VY]
    jbe .no                     ; wholly above it
    mov ax, [di+VID_CTX_VY]
    add ax, [di+VID_CTX_CH]
    cmp [bx+W_Y], ax
    jae .no                     ; wholly below it
    clc
    ret
.no:
    stc
    ret

; -----------------------------------------------------------------------------
; wm_reflows - will this window DRAW ITSELF INTO a box the kernel shortens?
;              (SPEC.md 39.16.3.1)
; in:       BX = the window
; out:      CF = 1 yes, it re-derives its layout from the live content box;
;           CF = 0 no, so its height is not to be reduced. Every register
;           preserved.
;
; THE KERNEL CANNOT SEE A LAYOUT, so it can only ask what the window has
; already said, and two things say it. WF_SIZABLE is a grow box, which moves
; the content box on the user's whim - an app that takes one has no choice but
; to lay out from the live one, and every one in this tree does (apps/telnet
; says so in as many words). SPEC.md 11.98's size-CHANGED handler is the other
; and covers the app that is NOT resizable and still follows: apps/calc is not
; sizable at all and re-folds its history pane on the notice, which is exactly
; the case this rule must not throw away.
;
; WF_KEEPH OUTRANKS BOTH, because it is the window saying the opposite in the
; first person (SPEC.md 11.93) - and apps/browser is both sizable and KEEPH,
; so the order is not academic.
;
; It is a question about the WINDOW and not about the geometry, so it is asked
; before any of wm_strad_fit's arithmetic: the cheapest way to not shorten a
; window is to not work out by how much.
; -----------------------------------------------------------------------------
wm_reflows:
    test byte [bx+W_FLAGS], WF_KEEPH
    jnz .no                     ; "not the kernel's to reduce" - and it is the
                                ; FIRST test for browser's sake, which is
                                ; sizable AND keeps its height
    test byte [bx+W_FLAGS], WF_SIZABLE
    jz .no                      ; (TEST clears CF: .no is CF = 0 already)
    stc
.no:
    ret

; -----------------------------------------------------------------------------
; wm_fit_box - EXT_FITBOX: the box for the display this window's ORIGIN is on
;              (SPEC.md 39.16.1)
; in:       BX = the window; AX/CX/SI/DI/DX = the primary's box and hard floor
; out:      the same five, for that display
; clobbers: AX, CX, DX, SI, DI, flags. FAR: its slot and ui_drag_size's
;           `push cs` + call are its callers.
;
; The ORIGIN and not the centre, deliberately: wm_disp_of's centre test is for
; deciding which monitor an app OWNS (docs/plans/completed/DUAL-DISPLAY-PLAN.md
; 6.5.1), and this is deciding which edges a frame may not pass - which is a
; question about the corner the clamps are written from. A window whose origin
; is in the dead zone gets the primary, the only answer that cannot leave it
; unreachable.
;
; ON THE PRIMARY THE CALLER'S FIVE ARE THE ANSWER, and it is handed them back
; untouched: menu bar to dock, the band's x extent a side strip narrows
; (SPEC.md 30.5) and its own height as the floor. A secondary has no menu bar
; and no dock, so its whole extent is desktop, and DX IS AN OUTPUT TOO (SPEC.md
; 11.93) - the bottom a window that will not fit the band may hang down to,
; which on a secondary is that display's own bottom (VY + CH). Two displays
; at most, so "not the primary" is display 1.
; -----------------------------------------------------------------------------
wm_fit_box:
    push ax                     ; (NO ext_one: with one display - a collapsed
    call ext_org_disp           ; desktop under this image - vid_disp_of asks
                                ; display 0 alone and answers 0 either way, so
                                ; the test bought nothing but its five bytes on
                                ; a fit). ZF = the origin is on the primary
    pop ax
    jz .out                     ; display 0: the primary's, as loaded
    mov ax, [vid_ctx + VID_CTX_SZ + VID_CTX_VX]
    mov cx, ax
    add cx, [vid_ctx + VID_CTX_SZ + VID_CTX_CW]
    mov si, [vid_ctx + VID_CTX_SZ + VID_CTX_VY]
    mov di, si
    add di, [vid_ctx + VID_CTX_SZ + VID_CTX_CH]
    mov dx, di
.out:
    retf

; --- WHICH DISPLAY A LANDING DECIDED ON (SPEC.md 39.16.4.2) -------------------
; ui_drag_size asks wm_disp_now ONCE and every step after it is answered from
; here, because the RESIZE it applies can stop the straddle being true: a
; 250x303 Arkanoid dropped over the seam takes the CGA's 208x156 and no longer
; reaches the CGA at all, so wm_kind_bank recorded the HERCULES against a CGA
; frame and the app's own OSAPI_WM_DISPLAY read the Hercules' 720x348 to lay
; out a 208-wide window. Two answers to one question, exactly as SPEC.md
; 39.16.4.1 already had to settle once - and this is the same defect one step
; further in, where the geometry moves between the two asks rather than the
; routine.
;
; The WINDOW is latched beside the answer so a handler that asks about some
; OTHER window during the notification gets the truth. IN THE IMAGE, with a
; real initialiser, and not resident (kernel size pass 13): every reader and
; writer is in this image, and a fresh load is exactly when "nothing armed" is
; right - wm_disp_now is asked from the first press after an Extend, long
; before any landing, and 0 is "nothing armed" only because wm_wins is well
; above it. CS: on every access, DS being the kernel's here.
; A MACRO, emitted LAST in the image by kernel.asm: the two are its scratch
; tail, so a KEPT image's drop zeroes them back to that fresh load's "nothing
; armed" (SPEC.md 2.8.3)
%macro EXT_SCRATCH 0
wm_lf_win:  dw 0
wm_lf_disp: db 0
%endmacro

; -----------------------------------------------------------------------------
; wm_disp_now - WHICH DISPLAY IS THIS WINDOW'S? (SPEC.md 39.16.4.1)
; in:       BX = the window
; out:      AL = the display index; every other register preserved
; clobbers: AX, flags
;
; **ONE ANSWER, because two of them disagreed and the field found it.** A
; straddling window is SIZED for the more restrictive of the two displays
; (WINDOW-SIZING-PLAN 12.2) and was TOLD about the one its origin sits on - so
; the Task Manager straddling a Hercules and a CGA was handed the CGA's frame
; and the Hercules' geometry, worked out that one column fits, and stayed one
; column in a window twice that wide. Both callers come here now.
;
; Not straddling - or in the dead zone, where nothing does - the origin is the
; only answer that cannot leave a window unreachable (39.17).
; -----------------------------------------------------------------------------
wm_disp_now:
    cmp [cs:wm_lf_win], bx      ; **A LANDING DECIDES THIS ONCE** (SPEC.md
    jne .ask                    ; 39.16.4.2): ui_drag_size arms the latch with
    mov al, [cs:wm_lf_disp]     ; the answer it acted on, because the RESIZE it
    ret                         ; then applies can stop the straddle being
.ask:                           ; true - and every step after it re-derived
    push dx                     ; the answer from the new geometry
    call wm_strads
    jnc .rest                   ; (taken only when it straddles: the common
    call ext_org_disp           ; case falls through, where the `jc .one`
    pop dx                      ; this replaced was a taken branch)
    ret

; wm_disp_rest, IN LINE (its one caller is the line above) - which of the two
; displays is the MORE RESTRICTIVE? out AL = 0 or 1, the display index.
;
; A STRADDLING WINDOW READS AS THE SMALLER CARD, which is what makes the seam
; one transition in each direction rather than two: dragging on from the
; straddle to the small display is then not a change of kind at all, so
; nothing resizes twice (WINDOW-SIZING-PLAN 12.2).
;
; The comparison is the USABLE BAND and not the raw extent, because the
; primary carries the menu bar and the dock and a secondary carries neither -
; a 348-row Hercules primary offers 304 rows where a 348-row secondary would
; offer 348. A tie goes to the primary, which is where windows are born.
.rest:
    call wm_sf_axis             ; DL = the axis they tile on
    push cx
    or dl, dl
    jz .x
    mov cx, [vid_dock_y0]
    sub cx, MBAR_H
    cmp [vid_ctx + VID_CTX_SZ + VID_CTX_CH], cx
    jmp short .cmp
.x:
    mov cx, [vid_band_xe]       ; the primary's USABLE width (SPEC.md 30.5)
    sub cx, [vid_band_x0]
    cmp [vid_ctx + VID_CTX_SZ + VID_CTX_CW], cx
.cmp:
    sbb al, al                  ; AL = -1 display 1 is SMALLER, 0 a tie or
    neg al                      ; better (the primary) - so 1 or 0
    pop cx
    pop dx
    ret

; ==== bringing display 1 up (SPEC.md 39.13, 39.19), from vidsel.inc ========
; -----------------------------------------------------------------------------
; ext_extend_b - EXT_EXTEND: vid_disp_init's Extend arm: set the second card's
;                mode, bank it as display 1, place it Right or Below, and make
;                the desktop the union
; in:  AL = the other display's adapter kind, AH = the primary's (vid_disp_init
;      .paired's registers, which the far call leaves as they were)
; out: CF = 0 and [vid_ndisp] = 2 - the ONLY place it becomes 2, the invariant
;      this image exists on (see the top of this file). mod_gone's CF = 1 is
;      the caller's `jc .single`, which is the refusal path. Clobbers AX
;      (the caller banks it). Far: its slot is its only caller.
;
; A VESA PRIMARY EXTENDS LIKE A VGA ONE (SPEC.md 120.12). This used to answer
; CF = 1 on one, as "a straddle arithmetic this cycle does not take", while
; vid_dual_ok said yes - the Display page's offer that could not act (D2).
; The arithmetic is per display already: vid_ctx_act publishes each record's
; depth (vid_depth_set), every VIDEXT hook sits below the display hook, and
; the driver's arrow restores the cell IT banked rather than re-deriving it
; from cur_drawn, which cur_move_multi's jump has already moved on
; -----------------------------------------------------------------------------
ext_extend_b:
    push bx                     ; the pointer where the user left it, on the
    push cx                     ; primary - vid_apply homes it to the centre
    push word [mouse_y]         ; and the user's place on the one display
    push word [mouse_x]         ; there was is still a place on display 0 (K8)
    call ext_kapply             ; the live block is the SECONDARY's now...
    EXK vid_setmode             ; ...which is what points this at the right
                                ; card, and what makes its 32KB/16KB clear
                                ; land on the right memory
    mov al, 1
    call ext_ctxcap             ; bank it as display 1 (this image's own)

    mov al, ah                  ; ...and back. No vid_setmode: the primary is
    call ext_kapply_eq          ; already in its mode with the splash on it;
                                ; 40:10 back to the primary's KIND, because
                                ; vid_setmode's CGA path flipped it to colour
                                ; and nothing else ever would (SPEC.md 39.11.2)
    xor al, al
    call ext_ctxcap             ; a no-op today - vid_apply has just republished
                                ; what vid_ctx_init banked - and 39.12's rule
                                ; followed mechanically rather than reasoned
                                ; about one instance at a time

    ; --- and WHERE display 1 sits (SPEC.md 39.19.2). The primary is at the
    ; origin either way, so one of the two words is 0 and the other is the
    ; primary's own extent - which vid_apply has just republished into the
    ; live block. Each arm writes BOTH words, so there is no pre-zero
    mov ax, [vid_cw]                  ; RIGHT: x = the primary's width...
    mov di, MBAR_H                    ; ...AND ITS TOP ROW IS THE DESKTOP'S,
                                      ; not the screen's (SPEC.md 39.19.3).
                                      ; The second monitor carries no menu
                                      ; bar, so aligning its row 0 with the
                                      ; primary's row 0 spends the first
                                      ; MBAR_H of it on a band no straddling
                                      ; window may enter - 20 of a CGA's 200
                                      ; rows, 10%. Aligning it with the
                                      ; DESKTOP BAND instead gives those rows
                                      ; back and costs nothing: the dead zone
                                      ; moves from below the card to above it
                                      ; and does not grow, mou_clamp is
                                      ; written against the union rather than
                                      ; against a rectangle (39.15.4), and
                                      ; ui_ylow already reads this very word
    cmp byte [vid_dlay], VID_L_BELOW
    jne .placed
    xor ax, ax                        ; BELOW: x = 0, y = the primary's height
    mov di, [vid_ch]
.placed:
    mov [vid_ctx + VID_CTX_SZ + VID_CTX_VX], ax
    mov [vid_ctx + VID_CTX_SZ + VID_CTX_VY], di

    call ext_two                ; the live block is display 0's again, and
    pop ax                      ; the DESKTOP is both of them now
    pop bx
    xor cl, cl                  ; ...and the pointer back on display 0
    call ext_mput
    pop cx
    pop bx
    clc
    retf

; ext_kapply_eq - [vid_kind] = AL, vid_apply, and 40:10 back to that kind
; ext_kapply    - [vid_kind] = AL and vid_apply
; ext_two       - two displays, display 0 current, and the union
; The three sequences the Extend arm and the bracket's restore both make.
; EACH FALLS INTO ITS LAST STEP (driver size pass 2): the three bodies below
; are this image's own copies of vidsel.inc's and viddet.inc's, and these are
; their only callers, so each is laid under the sequence that ends in it
; rather than called and returned from - a `call` and a `ret` less apiece.
; ...they are the two of vidsel.inc's this image needs WITHOUT the panel, and
; viddet.inc's apply: the bracket's restore (vid_fsx_leave, EXT_FSX's
; EXTF_LEAVE) runs with nothing but this image mounted, and the bodies are
; CTRL.DRV's otherwise (kernel size pass 13, KSW_SECT in kernel.asm)
ext_kapply_eq:
    call ext_kapply
VSW_EQUIP ext                   ; ext_equip (vidsel.inc), fallen into
ext_kapply:
    mov [vid_kind], al
VID_APPLY ext, EXK              ; ext_apply (viddet.inc: the panel, the boot
                                ; and this), fallen into
ext_two:
    mov word [vid_ndisp], 2     ; ndisp = 2, cur = 0: one word (vidsel.inc)
VSW_UNION ext, EXK              ; ext_desk_union (vidsel.inc), fallen into
VID_CTXCAP ext_ctxcap, ret      ; (vidsel.inc: the panel, the boot and this)

%ifdef SEAMCUT
; -----------------------------------------------------------------------------
; ext_fcut - SPEC.md 39.14.11: the one cell a display seam crosses, CUT
;            instead of dropped (font.inc's font_ch_cut until kernel size
;            pass 13; EXT_FCUT, behind font_ch_spill's [gfx_dnest] = 1 test)
;
; in:       CX = x, DX = y, LOCAL to the display font_char entered; AL = the
;           glyph's INDEX (the character less FONT_FIRST, font_char's own - it
;           was the character until kernel size pass 21); one of the two edge
;           tests has just failed
; out:      CF = 0 - font_seam_a holds this display's part of the cell, and the
;           spill has ALREADY been drawn on the display across the seam with
;           this one put back current. The caller draws font_seam_a in place
;           and must NOT re-test the edges: nothing is left outside them, and
;           the coordinates that failed have not moved
;           CF = 1 - refused, and 39.14.2's whole-cell drop stands
; clobbers: nothing but the flags
;
; The seam is a multiple of 8 and the cell's top-left is left of it, so the
; cell's two byte-columns fall one wholly each side: the cut lands exactly
; where the renderers already split, and neither of them gains an instruction.
; What is cut is the GLYPH, into the two scratch cells beside the table, and
; each half is then drawn by an ORDINARY font_char at ordinary VIRTUAL
; coordinates - which resolves its own display, runs its own clip region and
; picks its own renderer, because 39.14.10's question is asked per display and
; the two cards need not be alike.
;
; **The spill is drawn FIRST and this display's part built after it**, and that
; order is not a preference: a spill can run off the far display's OTHER edge
; and cut again, and that cut writes font_seam_a. Building ours last is what
; makes the recursion harmless - and it is bounded at two, because a spill sits
; at coordinate 0 in the axis it crossed and only one axis carries a seam.
; -----------------------------------------------------------------------------
ext_fcut:                       ; [gfx_dnest] = 1 was asked by the caller,
    cmp cx, [vid_cw]            ; font_ch_spill, before the far call
    jb .anchor                  ; ...is the ANCHOR even on this display? 39.2.1's
.no:                            ; dead zone answers with the primary, and a
    stc                         ; cell there fails the same edge test with
    retf                        ; nothing across it - and would cut for ever.
.anchor:                        ; (.no sits HERE, in short reach of every
    cmp dx, [vid_ch]            ; refusal below, as it sat above .live)
    jae .no
    test byte [vid_cw], 7       ; a width that is not a multiple of 8 would
    jnz .no                     ; leave our own half spilling into the next
                                ; row. 39.14.7.2 refuses an odd cut rather
                                ; than approximating it and so does this; every
                                ; adapter here is 640 or 720 wide, so what the
                                ; compare buys is the property, not the case
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp

    mov es, [font_seg]          ; ES:SI -> the source rows, wherever the table
    xor ah, ah                  ; is (SPEC.md 6) - and this is the same
    shl ax, 1                   ; arithmetic that will address the scratch
    shl ax, 1                   ; cell on the way back in. ZERO-extend the
    shl ax, 1                   ; index, and this is the ONE site with
                                ; no range test above it: AL is anything up to
    add ax, [font_base]         ; [font_last] (255 with the CP850 provider, an
    xchg ax, si                 ; (ES is font_char's to clobber: it banked it)
                                ; index of 223), or FONT_SEAM_A/_B under
                                ; [font_ch_on] - `cbw` would send an index
                                ; past 127 below the table (SPEC.md 6.7).
                                ; AX carries SI's old value out of
                                ; the xchg and is spent below - `mov al,1`
                                ; then ext_ctx_ptr, which takes its index in
                                ; AL (a branch: no `mul`), and the load after
                                ; it overwrites AX whole, so AH is no input

    mov bx, [vid_cw]            ; BX = k, this display's columns of the cell,
    sub bx, cx                  ; and BP = n, its rows. Both are 1..8: the
    cmp bx, 8                   ; anchor is on the display and the cell is 8
    jbe .kok
    mov bx, 8
.kok:
    mov bp, [vid_ch]
    sub bp, dx
    cmp bp, 8
    jbe .nok
    mov bp, 8
.nok:

    mov al, 1                   ; which axis carries the SEAM (39.19.2)? The
    call ext_ctx_ptr            ; second display's VX names it and no mode byte
    mov ax, [di+VID_CTX_VX]     ; has to be read - gfx_blit4's cut asks exactly
    or ax, ax                   ; this. vid_ctx_ptr keeps AX, which is why the
    jz .below                   ; index goes in through AL

    cmp bx, 8                   ; --- RIGHT: the seam is a COLUMN
    jae .part                   ; ...which this cell does not reach: its
                                ; overhang is a screen edge with nothing beyond
                                ; it, and .part clips it to what is here
    mov di, font_seam_b         ; B[i] = src[i] << k - the columns past the
    mov cx, bx                  ; seam, lifted to the far display's first. All
    mov ch, 8                   ; eight ROWS go: it runs its own y test, and
.bxr:                           ; its height is its own
    es lodsb                    ; (DF = 0, SPEC.md 1: SI walks itself, and the
    shl al, cl                  ; `sub si, 8` below puts it back either way)
    mov [ss:di], al
    inc di
    dec ch
    jnz .bxr
    sub si, 8                   ; SI back to the source, for .part
    add dx, [vid_oy]            ; ...and the spill goes AT the seam, at the
    mov cx, [vid_ox]            ; cell's own y
    add cx, [vid_cw]
    jmp short .spill

.below:                         ; --- BELOW: the seam is a ROW
    cmp bp, 8
    jae .part
    add cx, [vid_ox]            ; the spill's x is the cell's own, banked here
    push cx                     ; because the loop below wants CX
    mov di, font_seam_b         ; B[i] = src[i+n] - the rows past the seam,
    add si, bp                  ; lifted to the far display's first. All eight
    mov cx, 8                   ; COLUMNS go: it runs its own x test
    sub cx, bp
.byr:
    es lodsb
    mov [ss:di], al
    inc di
    loop .byr                   ; CX = 8 - bp, 1..7 (`jae .part` above proved
                                ; bp < 8). A CX of 0 would run 65,536 times -
                                ; and so would the `dec cx / jnz` this
                                ; replaces, to the iteration, so the hazard is
                                ; unchanged rather than introduced
    mov cx, bp                  ; ...and the rows the cell has not got there
    xor al, al                  ; are blank, which draws nothing at all,
.byz:                           ; text being transparent
    mov [ss:di], al
    inc di
    loop .byz                   ; CX = bp, 1..8
    sub si, 8
    pop cx
    mov dx, [vid_oy]
    add dx, [vid_ch]

.spill:
    mov al, [vid_cur]           ; 39.14.3 leaves the LAST display drawn on
    push ax                     ; current, so ours has to be named to come back
    dec byte [gfx_dnest]        ; the spill takes its own enter
    mov al, FONT_SEAM_B
    EXK font_ch_seam            ; (the two codes are private to this routine)
    inc byte [gfx_dnest]
    pop ax
    EXK vid_ctx_act             ; ...and this display is live again, which is
                                ; what the caller's fall-through rests on

.part:
    mov di, font_seam_a         ; A[i] = src[i] masked to the k columns and n
    mov cx, bx                  ; rows that are HERE, the rest zeroed. THE
    mov al, 0xFF                ; ZEROING IS THE WHOLE MASK: a blank row writes
    shr al, cl                  ; nothing, and a glyph with no ink past the
    not al                      ; seam leaves AL zero after the renderers' own
    mov ah, al                  ; shift - which their `or al, al / jz` skips
    mov cx, 8                   ; already. k = 8 shifts the byte away and `not`
.par:                           ; brings back FF, so no mask is no work
    es lodsb
    and al, ah
    dec bp                      ; ONE loop over all eight rows: the first n
    jns .pkeep                  ; (BP = n, 1..8, counted down to -1) keep
    xor al, al                  ; their columns and the rest are zeroed - what
.pkeep:                         ; two loops and a `jz` around the second did.
    mov [ss:di], al             ; BP is spent; the ladder gives it back
    inc di
    loop .par
    clc                         ; POP leaves the flags alone, so the answer
    pop bp                      ; survives - and the pops are written out, the
    pop di                      ; kernel's kret_bp ladder being no near call
    pop si                      ; away from the image
    pop dx
    pop cx
    pop bx
    pop ax
    retf
%endif

%ifndef NOBLITCUT
; -----------------------------------------------------------------------------
; ext_bcut - gfx_blit4's CUT (SPEC.md 39.14.7.2), EXTD.DRV's since kernel size
; pass 13 (it was gfx_blit4.cut, vga12.inc), and out of line there because no
; machine with one
; card and no blit that fits one display ever reaches it.
;
; 39.14.7.1's gate is binary: a block that fits one display keeps 5.4.1's fast
; path and a block that straddles gives it up ENTIRELY - every coalesced run
; becomes a gfx_fill at its own arrival, which is the 4.17x Set 63 measured. A
; straddle is not, though, a reason to give up the fast path on the pixels that
; do NOT straddle: displays are placed edge to edge (39.19.2), so there is
; exactly ONE seam, and either side of it is a block that fits one display.
;
; What the seam costs is a source pointer, and that is the whole feasibility
; question. A run carries no source (39.14.7) and a SUB-RECT does, so the
; second half has to start `n` pixels along - and the source is packed two
; pixels to a byte, high nibble leftmost, so it can only do that when `n` is
; EVEN. It is: the seam is the primary's own width, 640 or 720, and a window's
; content origin is a multiple of 8 (11.94). An odd cut is refused rather than
; approximated, and the refusal is 39.14.7's path, unchanged.
;
; The half that does not cross is the same case one axis along, and it is
; taken too: vid_span_one refuses a block that fits one display in x and hangs
; into the DEAD ZONE in y (39.2.1), and those rows are drawn by nobody. So a
; block that does not reach the seam at all is one forced pass rather than
; two, and the row loop's own `cmp bx, [vid_ch]` is what skips the rows that
; are not there.
;
; in:  AX = x, BX = y, CX = w, DX = h (VIRTUAL), ES:SI = source, BP = stride,
;      [gfx_blit_fd] = 0, no hook taken and no nest put up
; -----------------------------------------------------------------------------
ext_bcut:
    push ax                     ; vid_ctx_ptr answers in DI and DI is the
    mov al, 1                   ; caller's, banked at entry. Display 1 is at
    call ext_ctx_ptr            ; (VX, MBAR_H) on the RIGHT layout and (0, VY)
    pop ax                      ; on BELOW, so a NON-ZERO VX names the axis
    cmp word [di+VID_CTX_VX], 0 ; (39.19.2) and no mode byte has to be read -
    je .cutv                    ; asked in memory, so AX comes back at once
    mov di, [di+VID_CTX_VX]     ; ...and in DI, where the arithmetic wants it

    ; --- RIGHT: the seam is a COLUMN, and a column carries a nibble phase --
    sub di, ax                  ; DI = pixels of this block left of the seam
    jle .cutd1                  ; none: display 1 owns the whole of it
    cmp di, cx
    jge .cutd0                  ; all of them: display 0 does
    test di, 1
    jnz .odd                   ; AN ODD CUT (see above): the second half's
                                ; source would start on a LOW nibble, which no
                                ; path below can take. 39.14.7's mechanism is
                                ; still correct and is what happens
    push cx
    mov cx, di                  ; --- the left half, on display 0
    inc byte [gfx_blit_fd]      ; (0 -> 1: 0 on entry, see .cutd1)
    EXK gfx_blit4               ; ...which gives back EVERY register, DI and AX
    pop cx                      ; included - so the cut needs no banked state:
    sub cx, di                  ; --- the right half, on display 1, starts at
    add ax, di                  ; x + n, which IS the seam, and its source is
    shr di, 1                   ; n/2 BYTES along (size pass 9: this banked n
                                ; and the seam in two words it never needed)
    add si, di
    jmp short .cutd0            ; ...which is the second half's whole story

    ; --- BELOW: the seam is a ROW, and a row carries no parity at all ------
    ; The source advance is a whole number of STRIDES, so there is no even-cut
    ; test here and nothing to refuse. BP is SIGNED - Paint stores its canvas
    ; bottom row first and hands over a negative stride (42.9) - and `mul`
    ; leaves the same low sixteen bits as `imul` would, which is all that is
    ; being added to SI.
.cutv:
    mov di, [di+VID_CTX_VY]
    sub di, bx                  ; DI = rows of this block above the seam
    jle .cutd1
    cmp di, dx
    jge .cutd0
    push dx
    mov dx, di                  ; --- the top half, on display 0
    inc byte [gfx_blit_fd]      ; (0 -> 1)
    EXK gfx_blit4               ; (every register back, as above)
    pop dx
    sub dx, di                  ; --- and the bottom half, on display 1, at
    add bx, di                  ; y + n = the seam, its source n STRIDES along
    push ax
    push dx
    mov ax, di
    mul bp
    add si, ax
    pop dx
    pop ax
    jmp short .cutd0
    ; [gfx_blit_fd] is 0 on entry (gfx_blit4's .cut is past its own `jne
    ; .hkforce`) and gfx_blit4 writes it nowhere, so the display is COUNTED
    ; up rather than stored (size pass vsp1): .cutd1 from 0 is 2, .cutd0 from
    ; 0 is 1, and a two-pass case's second half, at 1 already, takes .cutd0's
    ; one step to 2
.cutd1:
    inc byte [gfx_blit_fd]      ; one pass on display 1: it does not reach
.cutd0:                         ; the seam and is in the dead zone in the
    inc byte [gfx_blit_fd]      ; other axis - or on display 0, the same
                                ; ...and the two-pass cases arrive at .cutd0
    EXK gfx_blit4               ; for their SECOND half, which is the same
    mov byte [gfx_blit_fd], 0   ; three instructions with the same display
    clc                         ; done: the caller's `jmp .pops` (CF = 0)
    retf
.odd:
    stc                         ; ...or refused, and the caller takes
    retf                        ; 39.14.7's path (CF = 1, which is mod_gone's)

%endif

; -----------------------------------------------------------------------------
; ext_b1cut - gfx_blit1's ROW cut (SPEC.md 39.14.7.3), ext_bcut's .cutv for a
; band. gfx_blit1_x's straddle path goes per 8px COLUMN, which cuts a column
; seam (Right) and no other: on Below every column crosses the row seam too,
; and each one was refused, met "already one column" and was dropped with
; CF = 0. Here the band is drawn as the rows above the seam and the rows from
; it, each a whole gfx_blit1 that resolves its own display, clip and pen - and
; a half that still does not fit (the dead zone across x) goes per column
; there, where each column fits or is not there.
;
; in:  gfx_blit1's arguments, VIRTUAL: AX = x, BX = y, CX = w, DX = rows,
;      ES:SI = the band, BP = its stride (signed); refused by vid_span_wh
; out: CF = 0 drawn (both halves); CF = 1 not a row cut - Right, or the seam
;      row is not strictly inside the band - and the caller goes per column.
;      Every register preserved
; -----------------------------------------------------------------------------
ext_b1cut:
    push di
    mov di, vid_ctx + VID_CTX_SZ    ; display 1's record
    cmp word [di+VID_CTX_VX], 0 ; a non-zero VX is the RIGHT layout (39.19.2),
    jne .no                     ; whose seam the columns already cut
    mov di, [di+VID_CTX_VY]
    sub di, bx                  ; DI = n, the band's rows above the seam
    jle .no
    cmp di, dx
    jge .no
    push dx
    mov dx, di                  ; --- the top n rows, on display 0
    EXK gfx_blit1               ; (every register back)
    pop dx
    push si
    push dx
    push ax
    mov ax, di                  ; --- the rest, from the seam: n strides along
    mul bp                      ; (low word: right for a NEGATIVE stride too)
    add si, ax
    pop ax
    pop dx
    push dx
    push bx
    add bx, di
    sub dx, di
    EXK gfx_blit1
    pop bx
    pop dx
    pop si
    pop di
    clc
    retf
.no:
    pop di
    stc
    retf

; -----------------------------------------------------------------------------
; ext_scut - gfx_scroll's COLUMN cut (SPEC.md 39.14.7.4). On the Right layout
; a scroll's rows never leave their card, so a rect across the seam is two
; scrolls by the same dy. "Refused = nothing moved" is the caller's contract,
; so the RIGHT half goes first - its own refusal moves nothing and covers
; display 1's rows and right edge, x2 + 1's grid and dy - and what could still
; refuse the LEFT half is asked before either moves: x1's grid, y2 on display
; 0 and the clip region holding the whole rect (virtual, [gfx_dnest] = 0).
;
; in:  gfx_scroll's arguments (AX..DX = x1, y1, x2, y2 VIRTUAL, SI = dy),
;      gfx_scroll having refused them
; out: CF = 0 both halves moved; CF = 1 not a cut (Below, no crossing, a
;      nested hook, or a half that would refuse) and nothing moved. Every
;      register preserved
; -----------------------------------------------------------------------------
ext_scut:
    cmp byte [gfx_dnest], 0     ; nested: the rect is an outer hook's local
    jne .no0
    push di
    mov di, [vid_ctx + VID_CTX_SZ + VID_CTX_VX]   ; DI = the seam - or 0,
    or di, di                   ; the BELOW layout, whose rows would cross
    jz .no                      ; cards (39.19.2)
    cmp ax, di
    jae .no                     ; x1 not left of it (unsigned: a negative x1 too)
    cmp cx, di
    jl .no                      ; x2 not right of it
    test al, 7
    jnz .no                     ; the left half's own grid test, asked first
    cmp dx, [vid_ctx + VID_CTX_CH]
    jge .no                     ; ...and its rows on display 0 (VY = 0)
    EXK wm_clip_test            ; ...and the region holding BOTH halves
    jc .no
    push ax
    mov ax, di                  ; --- [seam, x2], on display 1: the one that
    EXK gfx_scroll              ; may still refuse, and moves nothing if so
    pop ax
    jc .no
    push cx
    lea cx, [di-1]              ; --- [x1, seam - 1], on display 0
    EXK gfx_scroll
    pop cx
    pop di
    retf
.no:
    pop di
.no0:
    stc
    retf

%ifndef SEAMCUT
 %define EXT_REFUSE_WANTED
%endif
%ifdef NOBLITCUT
 %define EXT_REFUSE_WANTED
%endif
%ifdef EXT_REFUSE_WANTED
ext_refuse:                     ; a knob-compiled-out cut: CF = 1, the drop
    stc
    retf
%endif

; -----------------------------------------------------------------------------
; ext_e_menu - EXT_MENU (SPEC.md 12.4): a dropped menu on the display under
;              its anchor. UNGATED; CF IN is the selector, EXT_STRADS' shape:
;
;   CF = 1 in: menu_popup's clamp - AX = the menu's width, BX = CX = the
;          anchor x, DX = the anchor y, [menu_cnt] its items. Out CF = 0,
;          BX/DX = x1/y1 shifted wholly onto the display holding the anchor
;          (the primary for a point in the dead zone, 39.2.1), SI = the
;          width, AX and CX kept
;   CF = 0 in: menu_item_xor's highlight - AX..DX = the rect, virtual. Out
;          CF = 0, the XOR drawn on each display it touches (the menu is on
;          one, so that is one), every register kept
;
; CF = 1 out is one display - mod_gone, or this image over a collapsed
; desktop - and the caller's own one-display body runs, byte for byte what
; it ran before this entry existed.
;
; WHY BOTH ARE HERE: menu_popup clamped to [vid_pw]/[vid_ph] in virtual
; coordinates, so a right-press on a window on display 1 dropped its menu at
; the primary's right edge (qa-ext D1); and the highlight is VRAM-direct
; (vga_xor_fill_vram, below every display hook), so a menu that IS on
; display 1 would have its highlight drawn through display 0's geometry.
; Both run at the rate of a press or of an item crossed, so the far call
; they cost a one-display machine is mod_gone's few dozen clocks.
; -----------------------------------------------------------------------------
ext_e_menu:
    jnc .xor                    ; (read before anything writes CF; CF = 0
                                ; is the highlight, whose caller has it 0
                                ; already - size pass vsp1, -1 resident)
    call ext_one
    jb .r                       ; CF = 1: one display
    push ax
    push cx
    push di
    mov si, ax                  ; SI = the width
    mov ax, bx
    push bx
    mov bx, dx
    EXK vid_disp_of             ; AL = the display holding the anchor
    pop bx
    call ext_ctx_ptr            ; DI = its record
    mov ax, [di+VID_CTX_VX]     ; x1 <= VX + CW - width...
    add ax, [di+VID_CTX_CW]
    sub ax, si
    cmp bx, ax
    jle .xhi
    xchg bx, ax
.xhi:
    mov ax, [di+VID_CTX_VX]     ; ...and >= VX, last so it wins
    cmp bx, ax
    jge .xlo
    xchg bx, ax
.xlo:
    mov ax, [menu_cnt]          ; the height: menu_popup's arithmetic
    mov cl, 4
    shl ax, cl
    inc ax
    inc ax
    mov cx, [di+VID_CTX_VY]     ; y1 <= VY + CH - height...
    add cx, [di+VID_CTX_CH]
    sub cx, ax
    cmp dx, cx
    jle .yhi
    mov dx, cx
.yhi:
    mov cx, [di+VID_CTX_VY]     ; ...and >= VY, never above the menu bar's
    cmp cx, MBAR_H              ; row: display 0's VY is 0 and the bar its
    jge .yfl                    ; floor; display 1's is MBAR_H (Right) or
    mov cx, MBAR_H              ; the primary's height (Below)
.yfl:
    cmp dx, cx
    jge .ylo
    mov dx, cx
.ylo:
    pop di
    pop cx
    pop ax
    clc
.r: retf
.xor:
    call ext_one
    jb .r
    mov word [gfx_dfn], vga_xor_fill_vram   ; GFXDISP's second arm by hand:
    EXK gfx_disp_run            ; the menu's own mask, display by display
    clc
    retf

; ==== the way back into the kernel ==========================================
; exk_go - the far call EXK names, built by hand (dockmod.inc's dkk_* device
; made generic): the call left the address of `dw target` on the stack, and
; this turns that one word into a far return to just past it with cw_kretf's
; near return on top - the frame `push cs` + a near call to a per-routine stub
; used to build - and then RETFs into KERNEL_SEG:target, whose near `ret` lands
; on cw_kretf and its `retf` back here. Every register and the flags are
; preserved both ways (no ADD and no INC: LEA), so a kernel routine sees exactly
; what the site handed it.
;
; It is the cost of a COLD path: ~300 cycles a hop more than a stub, which is
; ~60 us on a 4.77MHz 8088 and a few dozen of them on a drag release that then
; repaints for tens of milliseconds. The two hops that are not cold do not come
; here: vid_ctx_ptr and vid_kind_of are near copies above. vid_disp_of,
; which ext_org_disp asks on OSAPI_WM_DISPLAY's path, does - its resident shim
; became a rare-door word (pass 19), and the door is ~420 clocks against this
; hop's ~390, so the word went too (kernel size pass 21). Its stack peak is 16
; bytes above the call, and every routine reached through it goes at least
; that deep once it is entered.
; -----------------------------------------------------------------------------
exk_go:                         ; ovlchk: builds its own far frame
    push ax                     ; STKBALANCE-OK: a far frame built by hand, its
    push ax                     ; four slots spent by the RETF below and by the
    PUSH_KCODE                  ; target's own return through cw_kretf. The
    push ax                     ; segment slot is PUSHED: DS is KERNEL_SEG
    push bp                     ; throughout the image
    mov bp, sp                  ; [bp+2] offset, [bp+4] segment, [bp+6] the
    push bx                     ; near return, [bp+8] the far return's offset
    mov bx, [bp+10]             ; and [bp+10] the call's own return, which
    mov [bp+10], cs             ; becomes the far return's CS
    mov word [bp+6], cw_kretf
    lea bx, [bx+2]              ; past the `dw`
    mov [bp+8], bx
    mov bx, [cs:bx-2]           ; ...which names the target
    mov [bp+2], bx
    pop bx
    pop bp
    retf
section .text
%endif
%ifdef KERN_MEGA                ; kernel.asm's [CSEG x] again (the head's
 %xdefine CSEG EXM_CSEGK        ; override)
%endif
