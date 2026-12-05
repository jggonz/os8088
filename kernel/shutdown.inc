; =============================================================================
; Confirmed shutdown (SPEC.md 12.3.2), inside CTRL.DRV.
; DS stays KERNEL_SEG; all private state is CS-relative. No resident buffers.
; =============================================================================
section .modu
modc_e_shutdown:
    call sd_confirm
    or al, al
    jnz .go
.out:                           ; both refusals' exit, in SHORT reach of each
    retf                        ; (kernel size pass 12)
.go:
    call cp_flush_close_x       ; flush without dropping the executing module
    cmp byte [cp_wdirty], 0
    jne .out                   ; the existing settings toast explains failure
    call COLD_SEG:drv_shutdown_x ; workers must still be able to yield here
    call KERNEL_SEG:cw_gfx_lock ; no GUI drawing after this point
    CURBAR_OFF                  ; the final wipe also covers the pointer, not just the bar
                                ; (mouse.inc's macro: nothing under NOCURDISK=1, which has no [cur_barok])
    mov bp, cur_unlazy          ; restore the cursor BEFORE wiping its background
    call sd_disp
    mov bp, sched_stop
    call sd_disp                ; BIOS IRQ0, PIT, mouse and speaker restored
    cli
%ifdef KERN_MEGA
    test byte [cpu_feat], CPU_F_PM  ; PROTECTED MODE takes IRQ0 through IDT
    jz .rmtick                  ; gate 20h, which still names sch_isr, so the
    push es                     ; scheduler ran on under the clock - and
    mov ax, MEGA_SEL_IDT        ; sched_stop's 0:20h is IVT 08h, which holds
    mov es, ax                  ; the BIOS's own tick for a reflection
    mov ax, [sch_old08]         ; (mega_pmtail). So the gate gets sch_old08,
    mov [es:MEGA_PIC_BASE*8], ax    ; mega_t08 (the ROM's half: 40:6C and
    mov ax, [sch_old08+2]       ; the motor count), and the IVT the ROM's
    mov [es:MEGA_PIC_BASE*8+2], ax  ; tick back (KERN-MEGA-PLAN 14.157).
    MEGA_SEG0 es                ; Here and not in sched_stop: kern_mega's
    mov ax, [mega_old08]        ; reboot is a warm reset, so Shut Down is
    mov [es:0x20], ax           ; the one caller that runs on, and CTRL.DRV
    mov ax, [mega_old08+2]      ; costs the kernel segment nothing
    mov [es:0x22], ax
    pop es
.rmtick:
%endif
    mov al, 0xFC               ; the BIOS timer, and the KEYBOARD: sched_stop gave
    out 0x21, al               ; int 09h back to the ROM, whose handler is what
                               ; answers Ctrl-Alt-Del with a warm reset
    cmp byte [cpu_tier], CPU_8086
    je .motor
    mov al, 0xFF
    out 0xA1, al
.motor:
    mov dx, 0x3F2
    mov al, 0x0C               ; FDC enabled, both floppy motors off
    out dx, al
    sti
%ifdef VID_EXT
    cmp byte [vid_kind], VID_VESA   ; A VESA DESKTOP (SPEC.md 120.4): its renderer
    jne .vga                    ; went with drv_shutdown_x above, and nothing the
    mov byte [vid_kind], VID_VGA    ; kernel draws can reach a packed mode - so
    call vid_apply              ; the card's own mode 12h: the VGA's geometry
.vga:                           ; and depth first (THIS image's vid_apply, the
                                ; panel's - the line below centres on
                                ; [vid_cw]), then the mode set below
%endif
    mov bp, vid_setmode
    call sd_disp                ; clear the display and reset planar state
%ifdef GFX_VGA                  ; (kern_small: unchanged, byte for byte)
    cmp byte [vid_ndisp], 2     ; EXTENDED: the other monitor is still
    jb .one                     ; scanning the desktop (SPEC.md 39.20.1) -
    call vid_disp_other         ; dark it, its mode left alone (AL = its
    mov bp, vid_blank_kind      ; kind, CTRL.DRV's own copy of the derivation)
    call sd_disp
.one:
%endif
    mov ax, [vid_cw]
    shr ax, 1
    mov dx, [vid_ch]            ; (read BEFORE the run: on kern_mega DS is the
    CSDO_ON                     ; image's inside it)
    mov [CSEG sd_l_cx], ax
    mov bx, ax                  ; ...and kept, for the line's x below
    sub ax, SPL_SPINB*4
    and ax, 0xFFF8
    mov [CSEG sd_l_spp], ax
    mov cl, 3
    shr ax, cl
    mov [CSEG sd_l_spx], ax
    shr dx, 1
    sub dx, 42
    mov [CSEG sd_l_spn], dx
    mov byte [CSEG sd_last], 0xFF   ; (sd_text below reads none of these)
    CSDO_OFF
    add dx, 58
    lea cx, [bx-140]
    mov si, sd_safe
    mov ax, 0x000F             ; startup splash's white on black
    call sd_text
.loop:
    mov ah, 1                  ; any other key is read and dropped, so the ROM's
    int 0x16                   ; buffer never fills and beeps at a held key
    jz .tick
    xor ah, ah
    int 0x16
    jmp .loop
.tick:
    call sd_clock
    mov cl, SPL_SPINSH
    shr ax, cl
    and al, 15
    cmp al, [cs:sd_last]
    je .idle
    CSDO mov [CSEG sd_last], al
    call sd_spin
.idle:
    hlt                        ; wake on IRQ0 or IRQ1; no scheduler or disk I/O
    jmp .loop

; A modal overlay owns the gfx lock, like menu tracking. It polls the same
; mouse state and BIOS keys as ui_task and keeps the pointer visible. Workers
; can finish while it yields; they cannot draw over the question.
sd_confirm:
    call KERNEL_SEG:cw_gfx_lock
    mov ax, [vid_cw]
    sub ax, 320
    shr ax, 1
    mov bx, [vid_ch]
    sub bx, 96
    shr bx, 1
    CSDO_ON                     ; (one run: kern_mega size pass 3)
    mov [CSEG sd_left], ax
    mov [CSEG sd_top], bx
    CSDO_OFF
    mov cx, ax
    add cx, 319
    lea dx, [bx+95]
    mov byte [gfx_color], CWHITE
    call KERNEL_SEG:cw_gfx_fill
    mov byte [gfx_color], CBLACK
    call KERNEL_SEG:cw_gfx_frame ; ...which, like the fill, keeps AX = left
    mov cx, ax                  ; and BX = top (gfx_* clobber the flags alone)
    add cx, 16
    lea dx, [bx+16]
    mov si, sd_question
    mov ax, (CWHITE << 8) | CBLACK
    call sd_text
    add dx, 16
    mov si, sd_save
    call sd_text
    xor ax, ax
    CSDO_ON
    mov [CSEG sd_arm], ax       ; sd_arm and sd_down, one store (%if below)
    mov [CSEG sd_prev], al
    CSDO_OFF
    call sd_rebuttons.draw      ; both buttons, then the pointer on
    CSDO mov byte [CSEG sd_active], 1
.poll:
    ; Redraw the pointer only when its hotspot actually moved.
    mov ax, [mouse_x]
    mov bx, [mouse_y]
    cmp ax, [cur_drawn_x]
    jne .move
    cmp bx, [cur_drawn_y]
    je .key
.move:
    mov bp, cur_move
    call sd_disp
.key:
    mov ah, 1
    int 0x16
    jz .mouse
    xor ah, ah
    int 0x16
    cmp al, 27
    je .cancel
    cmp al, 13
    je .yes
.mouse:
    mov al, [mouse_btn]
    and al, 1
    cmp al, [cs:sd_prev]
    je .track
    CSDO mov [CSEG sd_prev], al
    or al, al
    jz .release
    call sd_hit
    mov ah, al
    CSDO mov [CSEG sd_arm], ax   ; ...and sd_down, the byte after it
    call sd_rebuttons
    jmp .yield
.release:
    call sd_hit
    cmp al, [cs:sd_arm]
    jne .clear
    cmp al, 1
    je .yes
    cmp al, 2
    je .cancel
.clear:
    CSDO mov word [CSEG sd_arm], 0 ; and sd_down
    call sd_rebuttons
.track:
    cmp byte [cs:sd_prev], 0
    je .yield
    call sd_hit
    cmp al, [cs:sd_arm]
    je .highlight
    xor al, al
.highlight:
    cmp al, [cs:sd_down]
    je .yield
    CSDO mov [CSEG sd_down], al
    call sd_rebuttons
.yield:
    call KERNEL_SEG:cw_task_yield
    jmp .poll
.cancel:
    xor ax, ax                  ; AL = 0, and AL is the whole answer (the
    SKIPF2                      ; caller's `or al, al`): the skip's `test`
.yes:                           ; writes flags alone, nothing below reads them
    mov al, 1                   ; (driver size pass 2, -2)
.done:
    push ax
    mov bp, cursor_hide
    call sd_disp
    mov di, ui_ev
    mov bp, evq_drain           ; modal clicks consumed, package wakes owed
    call sd_disp
    mov ax, [cs:sd_left]        ; the panel goes like any window closing: the
    mov bx, [cs:sd_top]         ; damage pass over the rect it covered
    lea dx, [bx+95]             ; (SPEC.md 12.3.2), and not the whole desktop
    mov cx, ax                  ; - sd_confirm drew 320 x 96 at its top-left
    add cx, 319
    KDOOR wm_paint_dmg
    call KERNEL_SEG:cw_gfx_unlock
    CSDO mov byte [CSEG sd_active], 0
    pop ax
    ret

sd_rebuttons:
    mov bp, cursor_hide
    call sd_disp
.draw:                          ; sd_confirm's first paint: the pointer is off
    mov al, 1
    call sd_button
    mov al, 2
    call sd_button
    mov bp, cursor_show
    jmp sd_disp                 ; (driver size pass 2: kmod's tail)

; Both paint and hit-testing use the shared control rectangle.
sd_rect:
    mov bx, os88ui_krect
    mov cx, [cs:sd_left]
    add cx, 48
    mov si, sd_shutdown
    cmp al, 1
    je .first
    add cx, 128
    mov si, sd_cancel
.first:
    mov [bx], cx
    add cx, 95
    mov [bx+4], cx
    mov dx, [cs:sd_top]
    add dx, 60
    mov [bx+2], dx
    add dx, 23
    mov [bx+6], dx
    ret

sd_button:
    mov di, OS88UI_FILL
    cmp al, 1
    jne .flags
    or di, OS88UI_DEF
.flags:
    cmp al, [cs:sd_down]
    jne .up
    or di, OS88UI_DOWN
.up:
    call sd_rect
    call cp_stage
%ifdef KERN_SMALL
    call os88ui_kbtn            ; CTRL.DRV's own (fdlg.inc, OS88UI_KBTNIMG)
%else
    CPXC os88ui_kbtn            ; (os88ui_btn_f went: kernel size pass 15)
%endif
    ret

sd_hit:
    mov al, 1
.again:
    call sd_rect
    mov cx, [mouse_x]
    mov dx, [mouse_y]
    cmp cx, [bx]
    jb .next
    cmp cx, [bx+4]
    ja .next
    cmp dx, [bx+2]
    jb .next
    cmp dx, [bx+6]
    jbe .out
.next:
    inc al
    cmp al, 3
    jb .again
    xor al, al
.out:
    ret

; sd_disp - cw_mem_disp, near: BP = a KERNEL_SEG routine, called with every
; register as it stands. Ten sites spent five bytes each on the far call
; (CTRL.DRV size pass 1)
sd_disp:
    call KERNEL_SEG:cw_mem_disp
    ret

sd_text:
    push es
    PUSH_CSDATA
    pop es
    mov bp, font_run_x         ; ES:SI is the module string; DS stays KERNEL_SEG
    call sd_disp
    pop es
    ret

sd_spinadr:
    mov ax, [cs:sd_l_spn]
    mov bp, gfx_rowbase
    call sd_disp
    add ax, [cs:sd_l_spx]
    mov di, ax
    mov es, [vid_seg]
    ret

OS88_SPINNER sd, 0                   ; (a module's copy: CSDO on kern_mega)

sd_question db 'Shut down os8088?', 0
sd_save     db 'Save your work before continuing.', 0
sd_shutdown db 'Shut Down', 0
sd_cancel   db 'Cancel', 0
sd_safe     db 'You can now turn off your computer.', 0
; THE CONFIRMATION'S STATE, a macro so a kernel that KEEPS a dropped image
; (MOD_CACHE) declares it in CTRL.DRV's scratch tail (`.modcb`, kernel.asm):
; a Cancel returns, and these are the bytes it leaves behind (SPEC.md 2.8.3).
; The terminal path below them (sd_last, sd_l_*, the spinner's) never
; returns, so what it writes no later use of the image can read
%macro SD_SCRATCH 0
sd_left     SCR_W
sd_top      SCR_W
sd_active   SCR_B
sd_arm      SCR_B
sd_down     SCR_B               ; THE BYTE AFTER sd_arm: written as one word
sd_prev     SCR_B
%endmacro
%ifndef MODC_KEEP
    SD_SCRATCH
%endif
sd_last     db 0
sd_l_cx     dw 0
sd_l_spn    dw 0
sd_l_spx    dw 0
sd_l_spp    dw 0
sd_radd     dw 0
sd_rwbit    dw 0
sd_rwfix    dw 0
sd_cos      dw 64
sd_rbar     db 0
sd_rdig     db 0
sd_rowa     times SPL_SPINB db 0
sd_rowb     times SPL_SPINB db 0
sd_cos_tab  db 64, 59, 45, 24, 0, -24, -45, -59
            db -64, -59, -45, -24, 0, 24, 45, 59
