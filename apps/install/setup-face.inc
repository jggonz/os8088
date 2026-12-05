; The white sheet spans the fullscreen window. One layout supplies all
; painting, hit rectangles, and damage, with wider spacing on tall displays.
in_canvas:
    call OSAPI_WM_GEOM
    mov [in_screenw], cx
    mov [in_screenh], dx
    call OSAPI_WM_CONTENT
    mov [in_screenx], ax
    mov [in_screeny], dx
    mov [in_railx], ax
    mov cx, [in_screenw]
    shr cx, 1
    shr cx, 1
    and cx, -8
    mov [in_railw], cx
    add ax, cx
    add ax, IN_INSET
    mov [in_workx], ax
    neg cx
    add cx, [in_screenw]
    sub cx, 2 * IN_INSET
    mov [in_workw], cx

    add dx, IN_WORKY
    mov [in_worky], dx
    add dx, 4
    mov [in_art_y], dx
    mov ax, [in_screenh]
    sub ax, IN_WORKY + IN_FOOTERH + IN_BH + 6
    mov [in_buttony], ax

    ; Extra line spacing (AL) for 8px body lines, art height, the heading's
    ; lift (DH: 8 makes room for setup-type.inc's 2 x 2 heading, 0 keeps
    ; CGA's 8x8 one) and the rail pitch (DL).
    xor ax, ax
    mov cx, 48
    mov dx, IN_STEPP
    cmp word [in_screenh], 320
    jbe .spacing
    mov al, 4
    mov cl, 112
    mov dx, 8 * 256 + 19
    cmp word [in_screenh], 399
    jbe .spacing
    mov al, 8
    mov cl, 144
    mov dl, 29
    cmp word [in_screenh], 599
    jbe .spacing
    mov al, 12
    mov cl, 176
    mov dl, 43
.spacing:
    mov [in_art_h], cx
    cmp word [in_art_seg], 0
    jne .step_top
    xor cx, cx                       ; an art-free launch starts with the steps
.step_top:
    add cx, [in_art_y]
    add cx, 5
    mov [in_steps_y], cx
    mov [in_step_p], dl
    mov [in_headlift], dh
    mov cx, ax
    add cx, IN_RPITCH
    mov [in_rad+OS88UI_RD_PITCH], cx
    mov cx, ax
    add cx, IN_LP
    mov [in_linep], cx
    mov cl, IN_NL
    mul cl
    add ax, IN_BY
    mov cl, [in_headlift]
    add ax, cx
    mov [in_eraseh], ax
    ret

; Add the top of body row AL to DX. One layout supplies both live text and
; its selection-only repaint.
in_bodyrow:
    mul byte [in_linep]
    add dx, IN_L0
    add dx, ax
in_bodytop:
    push ax
    xor ax, ax
    mov al, [in_headlift]
    add dx, ax
    pop ax
    ret

; Same coordinate contract as OSAPI_WM_CONTENT, with the grid inset in setup.
in_work:
    cmp byte [in_full], 0
    je .window
    mov ax, [in_workx]
    mov dx, [in_worky]
    ret
.window:
    call OSAPI_WM_CONTENT
    ret

in_heading:
    mov si, [in_head]
    cmp byte [in_full], 0
    je .out
    xor bx, bx
    mov bl, [in_page]
    dec bx
    cmp bx, 3
    ja .out
    shl bx, 1
    mov si, [in_setupheads+bx]
.out:
    ret

in_fullface:
    push si
    mov cx, [in_screenx]
    add cx, 8
    mov dx, [in_screeny]
    add dx, 8
    mov si, in_brand
    call in_run
    mov cx, [in_screenx]
    add cx, [in_screenw]
    sub cx, IN_INSET + 8 * (in_edition_end - in_edition)
    mov si, in_edition
    call in_run

    call in_ink
    mov ax, [in_workx]
    sub ax, IN_INSET + 1
    mov cx, ax
    mov bx, [in_worky]
    mov dx, [in_screeny]
    add dx, [in_screenh]
    sub dx, IN_FOOTERH + 1
    call OSAPI_GFX_FILL              ; separate the steps from the current page

    mov cx, [in_railx]
    add cx, IN_LX
    mov dx, [in_screeny]
    add dx, [in_screenh]
    sub dx, 13
    mov si, in_keys
    call in_run

%ifdef IN_SETUP_ED
    call in_art                     ; the floppy, off SETUP.ART
%endif
    mov byte [in_oldstep], 0xff
    call in_steps
    mov byte [in_anim_drawn], 0
    call in_activity
    pop si
    ret

; Repaint the two affected labels when a page crosses a stage.
in_steps:
    push si
    xor bx, bx
    mov bl, [in_page]
    cmp bx, in_stage_map_end - in_stage_map
    jb .mapped
    xor bx, bx
.mapped:
    mov bl, [in_stage_map+bx]
    mov al, [in_oldstep]
    mov [in_oldstep], bl
    cmp al, bl
    je .out
    cmp al, IN_STEPS
    jae .all
    call in_step_label
    mov al, [in_oldstep]
    call in_step_label
    jmp short .out
.all:
    xor ax, ax
.row:
    call in_step_label
    inc ax
    cmp al, IN_STEPS
    jb .row
.out:
    pop si
    ret

; AL selects the label. The selected row is a 144-pixel opaque highlight.
in_step_label:
    push ax
    xor ah, ah
    mov bx, ax
    shl bx, 1
    mov si, [in_step_names+bx]
%ifdef IN_SETUP_ED
    cmp byte [in_setup], 0
    jne .position
    cmp al, 2                       ; desktop installs skip driver choices
    jb .position
    je .out
    dec ax
.position:
%endif
    mul byte [in_step_p]
    mov dx, [in_steps_y]
    add dx, ax
    mov cx, [in_railx]
    add cx, 8
    pop ax
    push ax
    cmp al, [in_oldstep]
    mov ax, (CWHITE << 8) | CBLACK
    jne .text
    mov ax, (IN_ACCENT << 8) | CWHITE
.text:
    push ax
    xchg al, ah
    call OSAPI_SET_COLOR
    mov ax, cx
    add cx, 18 * 8 - 1
    mov bx, dx
    dec bx
    dec bx
    dec dx
    call OSAPI_GFX_FILL
    add dx, 9
    mov bx, dx
    inc dx
    call OSAPI_GFX_FILL
    sub cx, 18 * 8 - 1
    sub dx, 9
    pop ax
    call OSAPI_FONT_RUN
.out:
    pop ax
    ret

; Frame the choices as a group. The selection marker is separate from
; the native radio dot, so a change writes only the old and new markers.
in_option_group:
    cmp byte [in_full], 0
    je in_option_pick.out
    call in_ink
    mov ax, [in_rad]
    sub ax, 8
    mov bx, [in_rad+2]
    dec bx
    dec bx
    mov cx, [in_rad+4]
    mov dx, [in_rad+6]
    inc dx
    call OSAPI_GFX_FRAME
    mov byte [in_focusmark], 0xff

in_option_pick:
    cmp byte [in_full], 0
    je .out
    mov al, [in_rad+OS88UI_RD_SEL]
    xchg al, [in_focusmark]
    cmp al, [in_focusmark]
    je .out
    mov ah, CWHITE
    call in_option_mark
    mov al, [in_focusmark]
    cmp al, [in_rad+OS88UI_RD_N]
    jae .out
    push si
    xor ah, ah
    mov si, ax
    mov bx, in_rad
    call os88ui_rad_dis
    pop si
    jc .out
    mov ah, IN_ACCENT
    jmp short in_option_mark
.out:
    ret

; AL is the row, AH the ink. Keep SI, which names the window to the caller.
in_option_mark:
    cmp al, [in_rad+OS88UI_RD_N]
    jae in_option_pick.out
    push ax
    mov al, ah
    call OSAPI_SET_COLOR
    pop ax
    mul byte [in_rad+OS88UI_RD_PITCH]
    mov bx, in_rad
    mov dx, [bx+2]
    add dx, ax
    call os88ui_radrowh
    sub ax, 10
    shr ax, 1
    add dx, ax
    mov bx, dx
    add dx, 9
    mov ax, [in_rad]
    sub ax, 6
    mov cx, ax
    add cx, 2
    call OSAPI_GFX_FILL
    ret

; Animate on real engine callbacks, which continue to arrive during the
; synchronous copy. The title update writes only its own opaque text band.
in_activity:
    push si
    push ax
    cmp byte [in_page], P_BUSY
    jne .idle
    cmp byte [in_logend], 0
    jne .idle
    mov byte [in_anim_drawn], 1
    xor bx, bx
    mov bl, [in_spin]
    and bl, 3
    shl bx, 1
    mov si, [in_activity_frames+bx]
    jmp short .draw
.idle:
    cmp byte [in_anim_drawn], 0
    je .out
    mov byte [in_anim_drawn], 0
    mov si, in_activity_idle
.draw:
    mov cx, [in_screenx]
    add cx, [in_screenw]
    sub cx, 12 * 8
    mov dx, [in_screeny]
    add dx, [in_screenh]
    sub dx, 13
    call in_run
.out:
    pop ax
    pop si
    ret

%ifdef PKG_MEGA
in_edition: db '286+ protected mode   ', IN_REL, 0
%else
in_edition: db '8088 real mode   ', IN_REL, 0
%endif
in_edition_end:
in_brand: db 'os8088 Setup', 0
in_keys: db 'N/P Select     B Back     Enter Continue', 0
in_setupheads: dw in_sh_drive, in_sh_slot, in_sh_mode, in_sh_confirm
in_sh_drive: db 'Choose a hard disk', 0
in_sh_slot: db 'Choose a partition', 0
in_sh_mode: db 'Choose what to keep', 0
in_sh_confirm: db 'Review your choices', 0

; Pages in numeric order: Welcome, Drive, Slot, Mode, Confirm, Apps, Done,
; Stop, Busy, Drivers, Media, Wire.
%ifdef IN_SETUP_ED
in_stage_map: db 0, 1, 1, 1, 3, 4, 5, 5, 4, 2, 0, 5, 0, 4
in_stage_map_end:
in_step_names: dw in_step_source, in_step_target, in_step_drivers
               dw in_step_review, in_step_copy, in_step_finish
%else                               ; no Drivers page, so no Drivers stage
in_stage_map: db 0, 1, 1, 1, 2, 3, 4, 4, 3
in_stage_map_end:
in_step_names: dw in_step_source, in_step_target
               dw in_step_review, in_step_copy, in_step_finish
%endif
in_step_source:  db '  Source          ', 0
in_step_target:  db '  Destination     ', 0
%ifdef IN_SETUP_ED
in_step_drivers: db '  Drivers         ', 0
%endif
in_step_review:  db '  Review          ', 0
in_step_copy:    db '  Copy            ', 0
in_step_finish:  db '  Finish          ', 0
in_activity_frames: dw in_activity0, in_activity1, in_activity2, in_activity3
in_activity0: db 'Copying .  ', 0
in_activity1: db 'Copying  . ', 0
in_activity2: db 'Copying   .', 0
in_activity3: db 'Copying  . ', 0
in_activity_idle: db '           ', 0

; Extra heading height applied to the text and controls on the same grid.
