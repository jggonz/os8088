; =============================================================================
; os8088 - tests/bpwalk/bpwalk.asm
;
; THE GATE'S PACKAGE for OSAPI_GFX_BLITP's region walk (SPEC.md 5.4.3.6, DI
; bit 14). Not shipped software: tests/blitpwalk.py boots a disk that opens
; it, opens a Disk window over it, and reads the glass.
;
; One window. Its W_PAINT and its OSAPI_WM_TIMER - re-armed every three ticks,
; arming its OWN clip region first (OSAPI_WM_CLIP_SET), the background
; painter's idiom, which is what makes the region real while another window
; covers part of it - put a 128x32 four-plane block down with ONE
; OSAPI_GFX_BLITP asking for the walk (DI bit 14). The
; block is the Browser's layout (apps/browser/brimage.inc): the four planes of
; a row interleaved, DI = a plane's bytes (16), BP = a row's (64). Its cells
; are 8 x 8 and cell (c, b) - byte column c, band of eight rows b - is colour
; (c + 5b) AND 15 on all four planes, so every one of the sixteen colours is
; in every band and every column, and a piece that loses a plane, its row or
; its column shows a colour in the wrong cell.
; =============================================================================

%include "os88api.inc"

    OS88_HEADER 'BPWLK', bw_entry, 0, OS88_HIGH | OS88_HIGHMEM

BW_COLS     equ 16              ; byte columns: 128 pixels
BW_ROWS     equ 32
BW_TICKS    equ 3

bw_entry:
    push si
    push ax
    mov si, bw_tpl
    call OSAPI_WM_CREATE            ; BX = window ptr, CF on table full
    jc .out
    OS88_REGION_MOVABLE
    mov ax, BW_TICKS
    call OSAPI_WM_TIMER
    clc
.out:
    pop ax
    pop si
    ret

; bw_paint - W_PAINT: SI = window, lock held
bw_paint:
    jmp bw_draw

; bw_ontimer - WC_ONTIMER: SI = window, lock held, the timer disarmed
bw_ontimer:
    mov bx, si
    mov ax, BW_TICKS
    call OSAPI_WM_TIMER
    mov bx, si
    call OSAPI_WM_CLIP_SET          ; the background painter's idiom (11.3)
    jc .none
    jmp bw_draw
.none:
    ret

; bw_draw - the block at the content's origin + (8, 8), x rounded up onto the
; byte grid (BLITP's own rule). SI = window. Keeps all
bw_draw:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    mov bx, si
    call OSAPI_WM_CONTENT           ; AX = content left, DX = content top
    add ax, 15
    and ax, 0FFF8h
    mov bx, dx
    add bx, 8
    push ds
    pop es                          ; ES:SI = our planes
    mov si, bw_blk
    mov di, BW_COLS | 0x4000        ; a plane's bytes, and walk the region
    mov bp, BW_COLS * 4             ; a row's: four planes
    mov cx, BW_COLS * 8
    mov dx, BW_ROWS
    call OSAPI_GFX_BLITP            ; CF = 1 refused: nothing to do
    pop es
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

bw_tpl:
    dw 20, 40, 300, 120             ; x, y, w, h
    dw bw_ttl, bw_cls
    OS88_CLASS bw_cls, 0, PAINT, bw_paint, ONTIMER, bw_ontimer

bw_ttl:     db 'BLITP walk', 0

bw_blk:
%assign r 0
%rep BW_ROWS
  %assign p 0
  %rep 4
    %assign c 0
    %rep BW_COLS
      %assign k ((c + 5 * (r / 8)) & 15)
      %if (k >> p) & 1
        db 0FFh
      %else
        db 0
      %endif
      %assign c c + 1
    %endrep
    %assign p p + 1
  %endrep
  %assign r r + 1
%endrep

    OS88_BSS 2
    OS88_IMAGE_END
