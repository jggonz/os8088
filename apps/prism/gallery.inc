; The stage has a thin registration line and eight pixels of gutter. Text
; tiles are complete opaque rows with a strip above and below. No covering
; fill behind a label, and no desktop text calls on a motion frame.
pr_rect:
    add ax, [pr_ox]
    add bx, [pr_oy]
    add cx, [pr_ox]
    add dx, [pr_oy]
    call OSAPI_GFX_FILL
    ret

; AX = ink / paper, CX = x, DX = y. SI = padded text, DI = width,
; BP = height. The caller chooses a full number of eight-pixel cells.
pr_tile:
    PR_SAVE
    push ax
    mov al, ah
    call OSAPI_SET_COLOR
    mov ax, cx
    mov bx, dx
    add cx, di
    dec cx
    mov di, bp
    sub di, 8
    shr di, 1
    add dx, di
    dec dx
    push ax
    push bx
    push cx
    call pr_rect
    pop cx
    pop bx
    pop ax
    mov dx, bx
    add dx, bp
    dec dx
    add bx, di
    push ax
    push bx
    add bx, 8
    call pr_rect
    pop dx
    pop cx
    add cx, [pr_ox]
    add dx, [pr_oy]
    pop ax
    call OSAPI_FONT_RUN
    PR_RESTORE
    ret

pr_chrome:
    mov bp, 24
    mov di, 88
    xor dx, dx
    xor cx, cx
    mov si, pr_brand
    mov ax, CYELLOW
    cmp byte [pr_device], 0
    je .brand
    mov ax, CWHITE
.brand:
    call pr_tile
    call pr_tabs
    ; The spectrum under the masthead is an unbroken rule in mono.
    xor si, si
    xor di, di
.stripe:
    mov al, [pr_spectrum + si]
    cmp byte [pr_device], 0
    je .colour
    mov al, CWHITE
.colour:
    call OSAPI_SET_COLOR
    mov ax, di
    mov bx, 24
    mov cx, di
    add cx, 55
    mov dx, 25
    call pr_rect
    add di, 56
    inc si
    cmp si, 8
    jb .stripe
    mov al, CBLACK
    call OSAPI_SET_COLOR
    xor ax, ax
    mov bx, 26
    mov cx, PR_WIDTH - 1
    mov dx, PR_TOP - 2
    call pr_rect
    mov bx, [pr_footer]
    sub bx, 7
    mov dx, [pr_footer]
    dec dx
    xor ax, ax
    mov cx, PR_WIDTH - 1
    call pr_rect
    mov bx, PR_TOP - 1
    mov dx, [pr_footer]
    sub dx, 8
    xor ax, ax
    mov cx, 6
    call pr_rect
    mov bx, PR_TOP - 1
    mov dx, [pr_footer]
    sub dx, 8
    mov ax, 265
    mov cx, 271
    call pr_rect
    mov bx, PR_TOP - 1
    mov dx, [pr_footer]
    sub dx, 8
    mov ax, 440
    mov cx, PR_WIDTH - 1
    call pr_rect
    mov bx, PR_TOP - 1
    mov dx, bx
    mov ax, 272
    mov cx, 439
    call pr_rect
    mov bx, [pr_footer]
    sub bx, 8
    mov dx, bx
    mov ax, 272
    mov cx, 439
    call pr_rect
    mov al, CCYAN
    cmp byte [pr_device], 0
    je .frame
    mov al, CWHITE
.frame:
    call OSAPI_SET_COLOR
    mov ax, [pr_ox]
    add ax, 7
    mov cx, ax
    add cx, 257
    mov bx, [pr_oy]
    add bx, PR_TOP - 1
    mov dx, bx
    add dx, [pr_height]
    inc dx
    call OSAPI_GFX_FRAME
    call pr_list
    jmp pr_footer_all

pr_tabs:
    mov bp, 24
    mov di, 72
    xor bx, bx
    xor dx, dx
    mov cx, 88
.tab:
    mov si, [pr_groups + bx]
    mov al, [pr_group]
    xor ah, ah
    shl ax, 1
    cmp bx, ax
    mov ax, CBLUE * 256 + CWHITE
    jne .send
    call pr_selected
.send:
    call pr_tile
    add cx, di
    add bx, 2
    cmp bx, 2 * PR_GROUPS
    jb .tab
    ret

pr_selected:
    mov ax, CLCYAN * 256 + CBLACK
    cmp byte [pr_device], 0
    je .out
    mov ax, CWHITE * 256 + CBLACK
.out:
    ret

pr_list:
    xor bx, bx
.next:
    call pr_label
    inc bx
    cmp bx, PR_COUNT
    jb .next
    ret

; BX = index. Each collection contributes six fixed-size captions.
pr_label:
    push bx
    mov ax, bx
    add al, '1'
    mov [pr_label_text + 2], al
    mov ax, 14
    mul bx
    mov cl, [pr_group]
    xor ch, ch
    mov si, cx
    shl si, 1
    mov si, [pr_names + si]
    add si, ax
    mov di, pr_label_text + 5
    push es
    push ds
    pop es
    mov cx, 7
    cld
    rep movsw
    pop es
    mov ax, [pr_pitch]
    mul bx
    add ax, PR_TOP
    mov dx, ax
    mov bp, [pr_pitch]
    mov cx, 272
    mov di, 168
    mov si, pr_label_text
    mov ax, CBLUE * 256 + CWHITE
    cmp bl, [pr_choice]
    jne .draw
    call pr_selected
.draw:
    call pr_tile
    pop bx
    ret

pr_footer_all:
    call pr_transport
    mov ax, CLGRAY * 256 + CBLACK
    cmp byte [pr_device], 0
    je .text
    mov ax, CWHITE * 256 + CBLACK
.text:
    mov cx, 112
    mov si, pr_single
    call pr_tile
    mov cx, 224
    mov si, pr_restart
    call pr_tile
pr_tour_tile:
    mov dx, [pr_footer]
    mov bp, 20
    mov di, 112
    mov cx, 336
    mov ax, CBLUE * 256 + CWHITE
    mov si, pr_tour_off
    cmp byte [pr_tour], 0
    je .draw
    call pr_selected
    mov si, pr_tour_on
.draw:
    jmp pr_tile

pr_transport:
    mov dx, [pr_footer]
    mov bp, 20
    mov di, 112
    xor cx, cx
    mov si, pr_pause
    mov ax, CBLUE * 256 + CWHITE
    cmp byte [pr_hired], 0
    je .busy
    cmp byte [pr_done], 0
    jne .finished
    cmp byte [pr_paused], 0
    je .draw
    mov si, pr_resume
    call pr_selected
    jmp short .draw
.busy:
    mov si, pr_retry
    jmp short .draw
.finished:
    mov si, pr_again
    call pr_selected
.draw:
    jmp pr_tile

; Always enter through the window's callbacks or the worker's tour,
; all of which hold the graphics lock. No state used by a running
; study is mutated here. pr_reset cancels its publication.
pr_key:
    PR_SAVE
    push ax
    call pr_origin
    pop ax
    cmp ah, KSC_RIGHT
    je .next
    cmp ah, KSC_LEFT
    je .prev
    cmp ah, KSC_DOWN
    je .down
    cmp ah, KSC_UP
    je .up
    cmp al, '1'
    jb .control
    cmp al, '6'
    ja .control
    sub al, '1'
    call pr_pick
    jmp short .out
.control:
    cmp al, ' '
    je .play
    cmp al, '.'
    je .step
    or al, 0x20
    cmp al, 'r'
    je .again
    cmp al, 't'
    jne .out
    call pr_touring
    jmp short .out
.step:
    call pr_step
    jmp short .out
.play:
    call pr_play
    jmp short .out
.again:
    call pr_again_now
    jmp short .out
.next:
    call pr_next
    jmp short .out
.prev:
    call pr_prev
    jmp short .out
.up:
    call pr_up
    jmp short .out
.down:
    call pr_down
.out:
    PR_RESTORE
    ret

pr_click:
    PR_SAVE
    push dx
    call pr_origin
    pop dx
    sub cx, [pr_ox]
    sub dx, [pr_oy]
    cmp cx, PR_WIDTH
    jae .out
    cmp dx, 24
    jb .tab
    cmp dx, [pr_footer]
    jae .control
    sub dx, PR_TOP
    cmp dx, [pr_height]
    jae .out
    cmp cx, 272
    jb .stage
    cmp cx, 440
    jae .out
    mov ax, dx
    xor dx, dx
    div word [pr_pitch]
    call pr_pick
    jmp short .out
.tab:
    mov ax, cx
    sub ax, 88
    jb .out
    mov cl, 72
    div cl
    call pr_select
    jmp short .out
.control:
    cmp cx, 112
    jb .play
    cmp cx, 224
    jb .step
    cmp cx, 336
    jb .restart
    call pr_touring
    jmp short .out
.restart:
    call pr_again_now
    jmp short .out
.step:
    call pr_step
    jmp short .out
.stage:
    sub cx, 8
    cmp cx, 256
    jae .out
.play:
    call pr_play
.out:
    PR_RESTORE
    ret

pr_play:
    cmp byte [pr_hired], 0
    jne .toggle
    jmp pr_paint
.toggle:
    cmp byte [pr_done], 0
    je .hold
    mov byte [pr_paused], 0
    jmp pr_again_now
.hold:
    call OSAPI_GET_TICKS
    mov [pr_start], ax
    xor byte [pr_paused], 1
    mov byte [pr_steps], 0
    jmp pr_transport

pr_step:
    cmp byte [pr_done], 0
    je .queue
    mov byte [pr_paused], 1
    jmp pr_again_now
.queue:
    cmp byte [pr_steps], 255
    je .out
    inc byte [pr_steps]
    mov byte [pr_paused], 1
    jmp pr_transport
.out:
    ret

pr_touring:
    xor byte [pr_tour], 1
    call OSAPI_GET_TICKS
    mov [pr_start], ax
    cmp byte [pr_tour], 0
    je .draw
    mov byte [pr_paused], 0
    mov byte [pr_steps], 0
    call pr_transport
.draw:
    jmp pr_tour_tile

pr_prev:
    mov al, [pr_choice]
    sub al, 1
    jnc pr_pick
    mov byte [pr_choice], PR_COUNT - 1
pr_up:
    mov al, [pr_group]
    sub al, 1
    jnc pr_select
    mov al, PR_GROUPS - 1
    jmp short pr_select

pr_next:
    mov al, [pr_choice]
    inc al
    cmp al, PR_COUNT
    jb pr_pick
    mov byte [pr_choice], 0
pr_down:
    mov al, [pr_group]
    inc al
    cmp al, PR_GROUPS
    jb pr_select
    xor al, al
pr_select:
    mov [pr_group], al
    call pr_tabs
    call pr_list
    jmp short pr_again_now

; For an in-group pick only two list rows can be different.
pr_pick:
    cmp al, [pr_choice]
    je pr_again_now
    xchg al, [pr_choice]
    xor ah, ah
    mov bx, ax
    call pr_label
    xor bx, bx
    mov bl, [pr_choice]
    call pr_label
pr_again_now:
    call pr_rewind
    call pr_blank
    jmp pr_transport

pr_rewind:
    mov byte [pr_reset], 1
    mov byte [pr_steps], 0
    mov byte [pr_done], 0
    mov byte [pr_valid], 0
    ret

pr_spectrum: db CLRED, CYELLOW, CLGREEN, CCYAN, CLCYAN, CLBLUE, CMAGENTA, CLMAGENTA
pr_groups: dw pr_shapes, pr_lights, pr_paths, pr_fx, pr_sets
pr_brand:   db ' P R I S M ',0
pr_shapes:  db ' Solids  ',0
pr_lights:  db '  Rays   ',0
pr_paths:   db ' Curves  ',0
pr_fx:      db ' Effects ',0
pr_sets:    db 'Fractals ',0
pr_pause:   db ' Space  Pause ',0
pr_resume:  db ' Space  Play  ',0
pr_again:   db ' Space  Rerun ',0
pr_retry:   db ' Busy - retry ',0
pr_single:  db '   .  Step    ',0
pr_restart: db '  R  Restart  ',0
pr_tour_off:db '  T  Tour off ',0
pr_tour_on: db '  T  Tour on  ',0
pr_label_text: times 21 db ' '
    db 0
