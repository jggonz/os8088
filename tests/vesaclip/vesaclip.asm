; =============================================================================
; os8088 - tests/vesaclip/vesaclip.asm
;
; THE GATE'S PACKAGE for OSAPI_GFX_BLITD under a covering window (SPEC.md
; 120.7, 120.11.3). Not shipped software: tests/vesaclip.py boots a disk that
; opens it, opens a Disk window over it, and reads the glass.
;
; One window. Its W_PAINT and - the point - its OSAPI_WM_TIMER, re-armed every
; three ticks, put the SAME 128x64 block of solid RGB565 red down with ONE
; OSAPI_GFX_BLITD: a 256-byte source row and a stride of ZERO, so every one
; of the 64 rows is that row. The timer draws OUTSIDE any damage repaint, with
; this window wherever the user left it - arming its own clip region first, as
; every background painter does (OSAPI_WM_CLIP_SET) - so when a window is above
; this one, every tick is a blit across it, and gfx_blitd either walks the clip region
; (the covering window is left alone) or clips to the display only (the
; covering window's pixels are painted red, again, every 165 ms).
; =============================================================================

%include "os88api.inc"

    OS88_HEADER 'VCLIP', vc_entry, 0, OS88_HIGH | OS88_HIGHMEM

VC_W        equ 128
VC_H        equ 64
VC_TICKS    equ 3

vc_entry:
    push si
    push ax
    mov si, vc_tpl
    call OSAPI_WM_CREATE            ; BX = window ptr, CF on table full
    jc .out
    OS88_REGION_MOVABLE
    mov ax, VC_TICKS
    call OSAPI_WM_TIMER             ; BX = window: the first blit
    clc
.out:
    pop ax
    pop si
    ret

; vc_paint - W_PAINT: SI = window, lock held, the content white-filled
vc_paint:
    jmp vc_draw

; vc_ontimer - WC_ONTIMER: SI = window, lock held, the timer already
; disarmed: re-arm it, then blit
vc_ontimer:
    mov bx, si
    mov ax, VC_TICKS
    call OSAPI_WM_TIMER
    mov bx, si
    call OSAPI_WM_CLIP_SET          ; the background painter's idiom (SPEC.md
    jc .none                        ; 11.3): arm the region of OUR window; CF =
    jmp vc_draw                     ; 1 is "not a pixel of it is showing"
.none:
    ret

; vc_draw - the block at the content's origin + (8, 8). SI = window. Keeps all
vc_draw:
    push ax
    push bx
    push cx
    push dx
    push si
    push bp
    push es
    mov bx, si
    call OSAPI_WM_CONTENT           ; AX = content left, DX = content top
    add ax, 8
    mov bx, dx
    add bx, 8
    push ds
    pop es                          ; ES:SI = our source row (a callback
    mov si, vc_row                  ; arrives with ES = the kernel's)
    xor bp, bp                      ; the stride: every row is the one
    mov cx, VC_W
    mov dx, VC_H
    call OSAPI_GFX_BLITD            ; CF = 1 off a packed display: nothing
    pop es
    pop bp
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

vc_tpl:
    dw 20, 40, 380, 230             ; x, y, w, h
    dw vc_ttl, vc_cls
    OS88_CLASS vc_cls, 0, PAINT, vc_paint, ONTIMER, vc_ontimer

vc_ttl:     db 'VESA clip', 0

vc_row:     times VC_W dw 0xF800    ; RGB565 red

    OS88_BSS 2
    OS88_IMAGE_END
