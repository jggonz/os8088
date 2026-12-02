; Dedicated setup chrome. The page grid inside the white pane is shared with
; the desktop wizard, including the button, radio, and log hit rectangles.
in_canvas:
    push bx
    push si
    call OSAPI_WM_GEOM
    mov [in_screenw], cx
    mov [in_screenh], dx
    call OSAPI_WM_CONTENT
    mov [in_screenx], ax
    mov [in_screeny], dx
    mov cx, [in_screenw]
    sub cx, IN_CANVASW
    shr cx, 1
    and cx, -8
    add ax, cx
    mov [in_railx], ax
    add ax, IN_RAILW + IN_RAILGAP
    mov [in_workx], ax
    mov cx, [in_screenh]
    sub cx, IN_CH
    shr cx, 1
    add cx, 6                       ; center the framed sheet and its title
    add dx, cx
    mov [in_worky], dx
    pop si
    pop bx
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

; SI = the wizard, lock held. The fullscreen paint reads in_full immediately.
in_leave_full:
    push ax
    push bx
    cmp byte [in_full], 0
    je .out
    mov byte [in_full], 0
    mov bx, si
    xor al, al
    call OSAPI_FULLSCREEN
    jnc .out
    mov byte [in_full], 1
.out:
    pop bx
    pop ax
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

in_chrome:
    push si
    ; Four disjoint strips expose the theme's desktop between the title
    ; and status bars. The WM supplies white paper underneath the sheet.
    mov ax, [in_screenx]
    mov bx, [in_screeny]
    add bx, IN_TITLEH
    mov cx, ax
    add cx, [in_screenw]
    dec cx
    mov dx, [in_worky]
    sub dx, 18
    call in_desktop_strip
    mov bx, [in_worky]
    add bx, IN_CH + 5
    mov dx, [in_screeny]
    add dx, [in_screenh]
    sub dx, IN_FOOTERH + 1
    call in_desktop_strip
    mov bx, [in_worky]
    sub bx, 17
    mov dx, [in_worky]
    add dx, IN_CH + 4
    mov cx, [in_railx]
    sub cx, 9
    call in_desktop_strip
    mov ax, [in_workx]
    add ax, IN_CW + 9
    mov cx, [in_screenx]
    add cx, [in_screenw]
    dec cx
    call in_desktop_strip

    mov al, CBLACK
    call OSAPI_SET_COLOR
    mov ax, [in_railx]
    sub ax, 8
    mov cx, [in_workx]
    add cx, IN_CW + 8
    call OSAPI_GFX_FRAME

    ; The front window's pinstriped title, with an opaque caption centred
    ; over the stripes. Keep the long horizontal rules thin on 200-line CGA.
    inc ax
    dec cx
    mov dx, bx
    add dx, 4
    mov di, 4
.stripe:
    push ax
    push bx
    push cx
    push dx
    mov bx, cx
    call OSAPI_GFX_HLINE
    pop dx
    pop cx
    pop bx
    pop ax
    add dx, 2
    dec di
    jnz .stripe
    add bx, 14
    mov dx, bx
    call OSAPI_GFX_FILL
    mov ax, [in_workx]
    sub ax, IN_RAILGAP / 2
    mov cx, ax
    inc bx
    mov dx, [in_worky]
    add dx, IN_CH + 3
    call OSAPI_GFX_FILL
    mov cx, [in_railx]
    add cx, (IN_CANVASW - 21 * 8) / 2
    mov dx, [in_worky]
    sub dx, 13
    mov si, in_sheet_caption
    call in_run

    mov ax, [in_screenx]
    mov cx, ax
    add cx, [in_screenw]
    dec cx
    mov bx, [in_screeny]
    add bx, IN_TITLEH - 1
    mov dx, bx
    call OSAPI_GFX_FILL
    mov bx, [in_screeny]
    add bx, [in_screenh]
    sub bx, IN_FOOTERH
    mov dx, bx
    call OSAPI_GFX_FILL
    mov cx, [in_screenx]
    add cx, 32
    mov dx, [in_screeny]
    add dx, 5
    mov si, in_brand
    call in_run
    mov cx, [in_screenx]
    add cx, [in_screenw]
    sub cx, 8 * (in_edition_end - in_edition)
    mov si, in_edition
    call in_run
    mov cx, [in_railx]
    mov dx, [in_screeny]
    add dx, [in_screenh]
    sub dx, 13
    mov si, in_keys
    call in_run

    push es
    push bp
    push ds
    pop es
    mov ax, (CWHITE << 8) | CBLACK
    call OSAPI_GFX_BLIT1_PEN
    mov si, in_chip
    mov bp, 2
    mov ax, [in_screenx]
    add ax, 8
    mov bx, [in_screeny]
    add bx, 4
    mov cx, 16
    mov dx, 10
    call OSAPI_GFX_BLIT1
    mov si, setup_floppy
    mov bp, 8
    mov ax, [in_railx]
    add ax, (IN_RAILW - 64) / 2
    mov bx, [in_worky]
    add bx, 4
    mov cx, 64
    mov dx, 48
    call OSAPI_GFX_BLIT1
    pop bp
    pop es

    mov byte [in_oldstep], 0xff
    call in_steps
    mov byte [in_anim_drawn], 0
    call in_activity
    pop si
    ret

; Bounds are inclusive. A short screen can put a sheet against a bar.
in_desktop_strip:
    cmp bx, dx
    ja .out
    cmp ax, cx
    ja .out
    push ax
    push bx
    push cx
    push dx
    call OSAPI_GFX_DESK
    pop dx
    pop cx
    pop bx
    pop ax
.out:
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
    mov ah, IN_STEPP
    mul ah
    mov dx, [in_worky]
    add dx, IN_STEPY
    add dx, ax
    mov cx, [in_railx]
    add cx, 8
    pop ax
    push ax
    cmp al, [in_oldstep]
    jne .inactive
    mov ax, (CBLACK << 8) | CWHITE
    call OSAPI_FONT_RUN
    jmp short .out
.inactive:
    call in_run
.out:
    pop ax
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
    mov cx, [in_workx]
    add cx, IN_CW - 11 * 8
    mov dx, [in_screeny]
    add dx, [in_screenh]
    sub dx, 13
    add cx, 32
    call in_run
.out:
    pop ax
    pop si
    ret

in_sheet_caption: db ' Hard Disk Installer ', 0
%ifdef PKG_MEGA
in_edition: db '286+ protected mode   ', IN_REL, 0
%else
in_edition: db '8088 real mode   ', IN_REL, 0
%endif
in_edition_end:
; The System menu DIP silhouette from kernel/menu.inc, §12.05.1.
in_chip: db 0x00,0x00, 0x3b,0x80, 0xff,0xe0, 0x3f,0x80, 0xff,0xe0
         db 0x3f,0x80, 0xff,0xe0, 0x3f,0x80, 0xff,0xe0, 0x3f,0x80
in_brand: db 'os8088 Setup', 0
in_keys: db 'Up/Down Select     Left Back     Enter Continue', 0
in_setupheads: dw in_sh_drive, in_sh_slot, in_sh_mode, in_sh_confirm
in_sh_drive: db 'Choose a hard disk', 0
in_sh_slot: db 'Choose a partition', 0
in_sh_mode: db 'Choose what to keep', 0
in_sh_confirm: db 'Review your choices', 0

; Pages in numeric order: Welcome, Drive, Slot, Mode, Confirm, Apps, Done,
; Stop, Busy, Drivers, Media, Wire.
in_stage_map: db 0, 1, 1, 1, 3, 4, 5, 5, 4, 2, 0, 5
in_stage_map_end:
in_step_names: dw in_step_source, in_step_target, in_step_drivers
               dw in_step_review, in_step_copy, in_step_finish
in_step_source:  db '  Source          ', 0
in_step_target:  db '  Destination     ', 0
in_step_drivers: db '  Drivers         ', 0
in_step_review:  db '  Review          ', 0
in_step_copy:    db '  Copy            ', 0
in_step_finish:  db '  Finish          ', 0
in_activity_frames: dw in_activity0, in_activity1, in_activity2, in_activity3
in_activity0: db 'Copying .  ', 0
in_activity1: db 'Copying  . ', 0
in_activity2: db 'Copying   .', 0
in_activity3: db 'Copying  . ', 0
in_activity_idle: db '           ', 0
