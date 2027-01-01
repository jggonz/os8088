; Prism (§152) — a 256 by 144 gallery, rendered by an ordinary desktop
; worker. No VRAM, FPU, palette changes or scene files.
%include "os88api.inc"
    OS88_HEADER 'Prism', pr_entry, 1, OS88_STACK_256 | OS88_HIGH | OS88_HIGHMEM
    OS88_ICON16
    dw 0x03c0,0x0ff0,0x3ffc,0xffff,0xffff,0xffff,0xffff,0xffff
    dw 0xffff,0xffff,0xffff,0xffff,0xffff,0x3ffc,0x0ff0,0x03c0
    dw 0x0000,0x03c0,0x0c30,0x300c,0x4812,0x6426,0x524a,0x4992
    dw 0x4182,0x4182,0x4182,0x4182,0x318c,0x0db0,0x03c0,0x0000
    OS88_ICON16_END

%macro PR_SAVE 0
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
%endmacro
%macro PR_RESTORE 0
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
%endmacro

%define GFXE_ASPECT
%define GFXE_ROWS
PR_WIDTH equ 448
PR_TOP   equ 32
PR_COUNT equ 6
PR_GROUPS equ 5

pr_entry:
    push ax
    push cx
    push dx
    push si
    call OSAPI_CPU_INFO
    mov [pr_cpu], al
    cmp al, CPU_286
    jb .size
    mov byte [pr_rows], 4
    cmp al, CPU_386
    jb .size
    mov byte [pr_rows], 8
.size:
    call OSAPI_VIDEO
    push cx
    push ax
    call gfxe_aspect
    mov cx, ax
    mov ax, 144
    call gfxe_rows
    cmp ax, 144
    jbe .height
    mov ax, 144
.height:
    ; Keep the sidebar on an integral grid. CGA has ten rows per item.
    xor dx, dx
    mov cx, PR_COUNT
    div cx
    mov [pr_pitch], ax
    mul cx
    mov [pr_height], ax
    add ax, PR_TOP + 8
    mov [pr_footer], ax
    add ax, 20 + TITLE_H + 1
    mov [pr_tpl + 6], ax
    pop ax
    sub ax, PR_WIDTH + 2
    shr ax, 1
    mov [pr_tpl], ax
    pop ax
    sub ax, [pr_tpl + 6]
    add ax, MBAR_H
    shr ax, 1
    mov [pr_tpl + 2], ax
    call pr_map
    mov si, pr_tpl
    call OSAPI_WM_CREATE
    jc .out
    mov [pr_win], bx
    OS88_REGION_MOVABLE
    clc
.out:
    pop si
    pop dx
    pop cx
    pop ax
    ret

pr_tpl: dw 0,0, PR_WIDTH+2,0, pr_title,pr_cls
    OS88_CLASS pr_cls, 0, PAINT, pr_paint, ONKEY, pr_key, ONCLICK, pr_click
pr_title: db 'Prism',0

; pr_group/choice and the transport are UI state. pr_item through
; pr_rows are the worker's snapshot. The lock protects selection changes
; and the front pointer. It is never held while a scene runs.
pr_win:     dw 0
pr_hired:   db 0
pr_height:  dw 0
pr_pitch:   dw 0
pr_footer:  dw 0
pr_front:   dw os88_image_end
pr_back:    dw os88_image_end + PR_PAGE
pr_ox:      dw 0
pr_oy:      dw 0
pr_group:   db 0
pr_choice:  db 0
pr_paused:  db 0
pr_steps:   db 0
pr_tour:    db 0
pr_start:   dw 0
pr_reset:   db 1
pr_valid:   db 0
pr_done:    db 0
pr_device:  db 0
pr_cpu:     db 0
pr_mono:    db 0
pr_kind:    db 0
pr_progressive: db 0
pr_item:    db 0
pr_phase:   db 0
pr_tick:    dw 0
pr_row:     db 0
pr_rows:    db 2
pr_from:    dw 0
pr_depth:   dw 0

; Current content coordinates, including moves served from the WM cache.
pr_origin:
    mov bx, [pr_win]
    call OSAPI_WM_CONTENT
    mov [pr_ox], ax
    mov [pr_oy], dx
    ret

; Use the planar probe on the actual target rectangle. A split across
; cards, a clipped edge or a kernel without BLITP gets the mono composer.
pr_probe:
    call pr_origin
    mov cx, 256
    add ax, 8
    mov bx, dx
    add bx, PR_TOP
    mov dx, [pr_height]
    mov di, 0xc000
    call OSAPI_GFX_BLITP
    mov al, 0
    adc al, 0
    cmp al, [pr_device]
    je .out
    mov [pr_device], al
    call pr_rewind
.out:
    ret

; Paint always has the last complete frame or contiguous prefix of rows.
pr_paint:
    PR_SAVE
    call pr_probe
    cmp byte [pr_hired], 0
    jne .draw
    mov ax, pr_worker
    mov bx, [pr_win]
    call OSAPI_TASK_SPAWN
    jc .draw
    mov byte [pr_hired], 1
    OS88_WORKER_RESTARTABLE pr_worker
.draw:
    call pr_chrome
    call pr_all
    PR_RESTORE
    ret

; A pointer swap publishes motion. A still is accumulated one band at a
; time. On the first band the entire cleared back page becomes the front.
pr_worker:
    mov bx, [pr_win]
    call OSAPI_TASK_ALIVE
    call OSAPI_GFX_LOCK
    mov bx, [pr_win]
    mov ax, KERNEL_SEG
    mov es, ax
    test word [es:bx + W_FLAGS], 2
    jz .idle
    call OSAPI_WM_TOP
    cmp bx, [pr_win]
    jne .idle
    ; Retry even a paused first frame if its last publication was clipped.
    cmp byte [pr_valid], 0
    je .first
    cmp byte [pr_paused], 0
    je .auto
    cmp byte [pr_steps], 0
    je .idle
    jmp short .ready
.auto:
    cmp byte [pr_tour], 0
    je .ready
    mov cx, 180
    cmp byte [pr_progressive], 0
    je .time
    cmp byte [pr_done], 0
    je .ready
    mov cx, 72
.time:
    call OSAPI_GET_TICKS
    sub ax, [pr_start]
    cmp ax, cx
    jb .ready
    mov bx, [pr_win]
    call OSAPI_WM_CLIP_SET
    jc .idle
    call pr_origin
    call pr_next
    call OSAPI_WM_CLIP_CLEAR
.first:
    mov al, [pr_group]
    mov [pr_kind], al
    xor ah, ah
    mov bx, ax
    mov al, [pr_modes + bx]
    mov [pr_progressive], al
    mov al, [pr_choice]
    mov [pr_item], al
    mov al, [pr_device]
    mov [pr_mono], al
    xor ax, ax
    mov [pr_tick], ax
    mov [pr_phase], al
    mov [pr_row], al
    mov [pr_reset], al
    call OSAPI_GET_TICKS
    mov [pr_start], ax
.ready:
    cmp byte [pr_done], 0
    je .compute
.idle:
    call OSAPI_GFX_UNLOCK
    mov ax, 2
    call OSAPI_TASK_SLEEP
    jmp pr_worker

.compute:
    call OSAPI_GFX_UNLOCK
    push ds
    pop es
    cld
    cmp byte [pr_row], 0
    jne .render
    mov di, [pr_back]
    mov cx, PR_PLANE / 2
    cmp byte [pr_mono], 0
    jne .clear
    mov cx, PR_PAGE / 2
.clear:
    xor ax, ax
    rep stosw
.render:
    xor bx, bx
    mov bl, [pr_kind]
    shl bx, 1
    call [pr_draws + bx]
    call OSAPI_GFX_LOCK
    mov ax, KERNEL_SEG
    mov es, ax
    mov bx, [pr_win]
    test word [es:bx + W_FLAGS], 2
    jz .cancel
    cmp byte [pr_reset], 0          ; a pick arrived while we were drawing
    jne .cancel
    cmp byte [pr_paused], 0
    je .publish
    ; A queued step (or the mandatory first picture) is allowed while
    ; paused. An intervening pause cancels an unsolicited in-flight frame.
    cmp byte [pr_valid], 0
    je .publish
    cmp byte [pr_steps], 0
    je .cancel
.publish:
    call OSAPI_WM_CLIP_SET
    jc .cancel
    call pr_origin
    call pr_commit
    call OSAPI_WM_CLIP_CLEAR
.cancel:
    call OSAPI_GFX_UNLOCK
    mov ax, 1
    call OSAPI_TASK_SLEEP
    jmp pr_worker

pr_commit:
    ; Charge a queued step only after a successful clip. The initial
    ; frame comes for free, even when the user has already queued a step.
    cmp byte [pr_valid], 0
    je .display
    cmp byte [pr_steps], 0
    je .display
    dec byte [pr_steps]
.display:
    mov word [pr_from], 0
    mov ax, [pr_height]
    mov [pr_depth], ax
    cmp byte [pr_row], 0
    jne .band
    mov ax, [pr_back]
    xchg ax, [pr_front]
    mov [pr_back], ax
    mov byte [pr_valid], 1
    jmp short .show
.band:
    ; The map can collapse adjacent logical rows. Include both ends,
    ; even if the first physical row also belonged to the previous band.
    xor bx, bx
    mov bl, [pr_row]
    xor ax, ax
    mov al, [pr_y + bx]
    mov [pr_from], ax
    add bl, [pr_rows]
    dec bx
    mov al, [pr_y + bx]
    inc ax
    sub ax, [pr_from]
    mov [pr_depth], ax
    mov cx, ax
    mov ax, [pr_from]
    mov dx, PR_STRIDE
    mul dx
    mov si, [pr_back]
    mov di, [pr_front]
    add si, ax
    add di, ax
    mov ax, PR_STRIDE/2
    mul cx
    mov dx, 1
    cmp byte [pr_mono], 0
    jne .copy
    mov dx, 4
.copy:
    push es
    push ds
    pop es
.plane:
    mov cx, ax
    rep movsw
    add si, PR_PLANE
    add di, PR_PLANE
    sub si, ax
    sub si, ax
    sub di, ax
    sub di, ax
    dec dx
    jnz .plane
    pop es
.show:
    mov bx, [pr_win]
    call OSAPI_WM_OBSCURED
    jc .clipped
    call OSAPI_WM_CLIP_CLEAR
.clipped:
    mov bx, [pr_from]
    mov dx, [pr_depth]
    call pr_blit
    inc word [pr_tick]
    add byte [pr_phase], 3
    cmp byte [pr_progressive], 0
    je .out
    mov al, [pr_rows]
    add [pr_row], al
    cmp byte [pr_row], 144
    jb .out
    mov byte [pr_done], 1
    call OSAPI_GET_TICKS
    mov [pr_start], ax
    call pr_transport
.out:
    ret

; Repaint from the published page, which includes the untouched black
; area below an unfinished rendering.
pr_all:
    cmp byte [pr_valid], 0
    je pr_blank
    xor bx, bx
    mov dx, [pr_height]
pr_blit:
    push es
    push ds
    pop es
    mov ax, bx
    mov cl, 5
    shl ax, cl
    mov si, [pr_front]
    add si, ax
    add bx, [pr_oy]
    add bx, PR_TOP
    mov ax, [pr_ox]
    add ax, 8
    mov cx, 256
    mov bp, PR_STRIDE
    cmp byte [pr_mono], 0
    jne .mono
    mov di, PR_PLANE | 0x4000
    call OSAPI_GFX_BLITP
    jnc .done
.mono:
    call OSAPI_GFX_BLIT1
    jnc .done
    pop es
    jmp pr_blank
.done:
    pop es
    ret

pr_blank:
    mov al, CBLACK
    call OSAPI_SET_COLOR
    mov ax, 8
    mov bx, PR_TOP
    mov cx, 263
    mov dx, [pr_height]
    add dx, PR_TOP - 1
    jmp pr_rect

%include "os88gfx.inc"
%include "raster.inc"
%include "gallery.inc"
%include "solids.inc"
%include "rays.inc"
%include "curves.inc"
%include "effects.inc"
%include "fractals.inc"

; Each collection supplies one callback and a fixed-width list of titles.
; Mode 0 replaces the frame. Mode 1 adds a strip and stops at the bottom.
pr_draws: dw pr_solids, pr_rays, pr_curves, pr_effects, pr_fractals
pr_names: dw ps_names, py_names, pc_names, pe_names, pf_names
pr_modes: db 0, 1, 0, 0, 1
    OS88_BSS 2 * PR_PAGE
    OS88_IMAGE_END
