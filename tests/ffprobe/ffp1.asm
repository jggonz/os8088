; =============================================================================
; os8088 - tests/ffprobe/ffp1.asm
;
; FFP1: Floppy Flipper's probes P1 and P3 (docs/plans/completed/FLOPPY-FLIPPER-PLAN.md
; section 18). NEVER shipped and not a suite row: tests/ffprobe/ffp1.py
; builds it onto a scratch floppy with the table's picture and drives it.
;
;  P1  Does an UNCHAINED 320x200 in 256 colours scroll a 320x600 table by the
;      CRTC start address alone? The whole table is in VRAM (80 addresses a
;      line, 600 lines, 48,000 of a plane's 65,536); nothing is copied to
;      scroll it.
;  P3  What does PALETTE ANIMATION cost? Six colour cycles - 56 colours -
;      are rotated by rewriting DAC entries right after vertical sync begins,
;      once by a plain loop and once unrolled. The host counts the clocks
;      between fp_dac0 and fp_dac1.
;
; PORTED, not written (docs/plans/completed/FLOPPY-FLIPPER-REUSE.md):
;   the mode     apps/video/video.asm vp_scrset with vp_vt200m: FSXM_MODEX,
;                then mode 13h's 400-line vertical timing written back
;                (SPEC.md 98.1.3.1.1). The kernel has cleared the planes.
;   the upload   apps/1942/video.inc n_loadgfx's way: pixel-order bytes, every
;                fourth one to a plane, one sequencer write a plane.
;   the wait     tests/vgaprobe vp_vsrise: out of sync, then into it.
;   the start    high byte then low, as bz_flip does.
; NEW here, with no ancestor in the tree: the palette cycle (fp_cycle).
;
; Keys in the bracket: 0-4 the camera's speed in lines a frame (0, 1, 2, 4,
; 8); U the unrolled DAC writer, L the looped one; C cycles on/off; Esc out.
; =============================================================================

%include "os88api.inc"

    OS88_HEADER 'FFP1', fp_entry

FP_CONT_W   equ 340
FP_CONT_H   equ 44
FP_W        equ 320
FP_H        equ 600                 ; the table, lines
FP_VIEW     equ 200
FP_STRIDE   equ 80                  ; plane bytes a line
FP_CHUNK    equ 5120                ; a read: 10 sectors, 16 lines of 320
FP_NCYC     equ 6
FP_CYCCOL   equ 56                  ; the six cycles' colours, together
FP_EVERY    equ 3                   ; a cycle step every 3 frames (35/3 a second)

; -----------------------------------------------------------------------------
fp_entry:
    push si
    xor bx, bx
    call OSAPI_FSX_CAPS             ; AX = the modes this display offers
    mov [fp_caps], ax
    mov si, fp_tpl
    call OSAPI_WM_CREATE
    pop si
    ret

; fp_paint - W_PAINT: the legend and the last answer
fp_paint:
    push si
    mov bx, si
    call OSAPI_WM_CONTENT
    mov [fp_wx], ax
    mov [fp_wy], dx
    mov si, fp_legend
    mov dx, 6
.l:
    lodsw
    or ax, ax
    jz .r
    push si
    mov si, ax
    mov cx, [fp_wx]
    add cx, 6
    push dx
    add dx, [fp_wy]
    mov ax, (CWHITE << 8) | CBLACK
    call OSAPI_FONT_RUN
    pop dx
    add dx, 10
    pop si
    jmp short .l
.r:
    pop si
    ret

; fp_onkey - W_ONKEY: Enter runs it
fp_onkey:
    push si
    cmp al, 13
    jne .r
    test word [fp_caps], 1 << FSXM_MODEX
    jz .no
    mov bx, si
    mov ax, fp_main
    xor cx, cx
    call OSAPI_FSX_RUN
    jnc .back
.no:
    mov byte [fp_res], 'N'
.back:
    pop si
    push si
    mov bx, si
    call OSAPI_WM_CLIP_SET
    jc .r
    call fp_paint
.r:
    pop si
    ret

; =============================================================================
; fp_main - the bracket: DS = CS = ours, SI = the window, ES = KERNEL_SEG
; =============================================================================
fp_main:
    push es
    cld
    push ds
    pop es
    mov al, FSXM_MODEX
    mov di, fp_info
    call OSAPI_FSX_MODE
    jnc .mode
    mov byte [fp_res], 'M'
    jmp fp_out
.mode:
    call fp_mode200
    call fp_loadpal
    jc fp_fail
    call fp_upload
    jc fp_fail
    call fp_cycinit
    mov byte [fp_res], 'K'
    mov word [fp_line], 0
    mov word [fp_vel], 2
    mov byte [fp_dir], 1
    mov byte [fp_unroll], 1
    mov byte [fp_cycon], 1
    mov byte [fp_wait], FP_EVERY

; --- the frame: half the refresh, 35 a second ---------------------------------
fp_frame:
    call fp_vsrise                  ; vertical sync begins now
fp_dac0:
    cmp byte [fp_cycon], 0
    je fp_dac1
    dec byte [fp_wait]
    jnz fp_dac1
    mov byte [fp_wait], FP_EVERY
    call fp_cycle
fp_dac1:
    call fp_camera
    call fp_start
fp_done:
    inc word [fp_frames]
    call fp_vsrise                  ; ...and the refresh in between is skipped
    mov ah, 1
    int 16h
    jz fp_frame
    xor ah, ah
    int 16h
    cmp al, 27
    je fp_out
    call fp_key
    jmp short fp_frame
fp_fail:
    mov byte [fp_res], 'F'
fp_out:
    pop es
    ret

; fp_key - AL = a key
fp_key:
    cmp al, '0'
    jb .l
    cmp al, '4'
    ja .l
    sub al, '0'
    mov bx, fp_speeds
    xlat
    xor ah, ah
    mov [fp_vel], ax
    ret
.l:
    or al, 20h
    cmp al, 'u'
    jne .k1
    mov byte [fp_unroll], 1
.k1:
    cmp al, 'l'
    jne .k2
    mov byte [fp_unroll], 0
.k2:
    cmp al, 'c'
    jne .k3
    xor byte [fp_cycon], 1
.k3:
    ret

; fp_camera - the line at the top of the view: back and forth over the table
fp_camera:
    mov ax, [fp_line]
    mov bx, [fp_vel]
    cmp byte [fp_dir], 0
    jne .down
    sub ax, bx
    jns .set
    xor ax, ax
    mov byte [fp_dir], 1
    jmp short .set
.down:
    add ax, bx
    cmp ax, FP_H - FP_VIEW
    jbe .set
    mov ax, FP_H - FP_VIEW
    mov byte [fp_dir], 0
.set:
    mov [fp_line], ax
    ret

; fp_start - the CRTC start address for [fp_line]: 80 addresses a line. High
; byte, then low (bz_flip's order)
fp_start:
    mov ax, [fp_line]
    mov bx, FP_STRIDE
    mul bx
    mov bx, ax
    mov dx, 3D4h
    mov al, 0Ch
    mov ah, bh
    out dx, ax
    inc al
    mov ah, bl
    out dx, ax
    ret

; fp_vsrise - wait for vertical sync to begin (out of it, then into it):
; tests/vgaprobe's vp_vsrise
fp_vsrise:
    mov dx, 3DAh
    mov cx, 0FFFFh
.a:
    in al, dx
    test al, 8
    loopnz .a
    mov cx, 0FFFFh
.b:
    in al, dx
    test al, 8
    loopz .b
    ret

; fp_mode200 - FSXM_MODEX made 320x200: mode 13h's vertical timing written
; back (apps/video/video.asm vp_scrset, table vp_vt200m). CR09 keeps
; FSXM_MODEX's 41h, so each row is still two scan lines
fp_mode200:
    mov dx, 3D4h
    mov al, 11h                     ; CR0-7 unprotected (CR11 bit 7)
    out dx, al
    inc dx
    in al, dx
    and al, 7Fh
    out dx, al
    dec dx
    mov ax, 2813h                   ; the Offset: 40 words, 80 bytes a row
    out dx, ax
    mov dx, 3C4h                    ; the sync polarities, under a
    mov ax, 0100h                   ; synchronous reset of the sequencer
    out dx, ax
    mov dx, 3C2h
    mov al, 63h
    out dx, al
    mov dx, 3C4h
    mov ax, 0300h
    out dx, ax
    mov dx, 3D4h
    mov si, fp_vt200
.vt:
    lodsw                           ; AL = the register, AH = its value
    or al, al
    jz .r
    out dx, ax
    jmp short .vt
.r:
    ret

; fp_loadpal - EHPAL.BIN: 768 bytes, 6 bits a gun. Into the DAC whole
fp_loadpal:
    push es
    push ds
    pop es
    mov si, fp_n_pal
    mov bx, fp_pal
    xor dx, dx
    mov cx, 768
    call OSAPI_FILE_READ
    pop es
    jc .r
    mov dx, 3C8h
    xor al, al
    out dx, al
    inc dx
    mov si, fp_pal
    mov cx, 768
.l:
    lodsb
    out dx, al
    loop .l
    clc
.r:
    ret

; fp_upload - EHTBL.BIN: 192,000 bytes, a byte a pixel in reading order, read
; 16 lines at a time and dealt to the four planes (every fourth byte to a
; plane, one sequencer write a plane: n_loadgfx's way)
fp_upload:
    push es
    push ds
    pop es
    mov di, fp_cur                  ; a zeroed cursor reads from the start
    mov cx, FSEQ_SIZE
    xor al, al
    rep stosb
    mov word [fp_vo], 0
.chunk:
    push ds
    pop es
    mov si, fp_n_tbl
    mov dx, ds
    mov bx, fp_buf
    mov cx, FP_CHUNK
    mov di, fp_cur
    call OSAPI_FILE_READ_SEQ
    jc .r
    or ax, ax
    jz .ok                          ; (the end)
    xor dx, dx
    mov bx, FP_W
    div bx                          ; AX = the lines this chunk holds
    mov [fp_n], ax
    mov es, [fp_info + FSI_SEG]
    xor bx, bx                      ; BX = the plane
.plane:
    mov cl, bl
    mov ah, 1
    shl ah, cl
    mov al, 2
    mov dx, 3C4h
    out dx, ax                      ; the map mask: this plane alone
    lea si, [fp_buf + bx]
    mov di, [fp_vo]
    mov dx, [fp_n]
.line:
    mov cx, FP_STRIDE
.px:
    movsb
    add si, 3
    loop .px
    dec dx
    jnz .line
    inc bx
    cmp bx, 4
    jb .plane
    mov ax, [fp_n]
    mov bx, FP_STRIDE
    mul bx
    add [fp_vo], ax
    jmp short .chunk
.ok:
    mov dx, 3C4h
    mov ax, 0F02h                   ; all four planes again
    out dx, ax
    clc
.r:
    pop es
    ret

; fp_cycinit - each cycle's colours, TWICE over and back to back, so that a
; rotation is a run of consecutive bytes starting at 3 x the phase: no
; modulus in the writer
fp_cycinit:
    push es
    push ds
    pop es
    mov bx, fp_cyc
    mov di, fp_dbl
    mov dx, FP_NCYC
.c:
    mov [bx + 4], di                ; this cycle's doubled run
    mov byte [bx + 3], 0            ; phase 0
    mov ah, 2
.twice:
    mov al, [bx]                    ; base index
    push ax
    xor ah, ah
    mov si, ax
    shl si, 1
    add si, ax                      ; 3 x the index
    add si, fp_pal
    mov al, [bx + 1]                ; length
    mov cx, ax
    shl cx, 1
    add cx, ax                      ; 3 x the length
    rep movsb
    pop ax
    dec ah
    jnz .twice
    add bx, 6
    dec dx
    jnz .c
    pop es
    ret

; fp_cycle - one step of all six cycles, written to the DAC. The twinkle
; (the last) steps on alternate calls. [fp_unroll] picks the writer
fp_cycle:
    inc byte [fp_step]
    mov bx, fp_cyc
    mov bp, FP_NCYC
.c:
    cmp bp, 1                       ; the twinkle: every other step
    jne .go
    test byte [fp_step], 1
    jnz .next
.go:
    mov al, [bx + 3]                ; the phase, stepped by the cycle's turn
    add al, [bx + 2]                ; +1 winds down the indices, -1 up
    jns .p1
    add al, [bx + 1]
.p1:
    cmp al, [bx + 1]
    jb .p2
    sub al, [bx + 1]
.p2:
    mov [bx + 3], al
    xor ah, ah
    mov si, ax
    shl si, 1
    add si, ax
    add si, [bx + 4]                ; SI = the run, from this phase
    mov dx, 3C8h
    mov al, [bx]
    out dx, al                      ; the first index; the DAC counts on
    inc dx
    mov al, [bx + 1]
    xor ah, ah
    mov cx, ax
    shl cx, 1
    add cx, ax                      ; CX = the bytes
    cmp byte [fp_unroll], 0
    jne .un
.l:
    lodsb
    out dx, al
    loop .l
    jmp short .next
.un:
    mov ax, 48                      ; enter the unrolled run CX pairs from its end
    sub ax, cx
    shl ax, 1                       ; (a pair is two bytes of code)
    add ax, fp_unrolled
    jmp ax                          ; STKBALANCE-OK: a jump into straight code
.next:
    add bx, 6
    dec bp
    jnz .c
    ret

fp_unrolled:
%rep 48
    lodsb
    out dx, al
%endrep
    jmp short fp_cycle.next

; --- data ---------------------------------------------------------------------
fp_speeds:  db 0, 1, 2, 4, 8
fp_vt200:   db 0x06, 0xBF, 0x07, 0x1F, 0x10, 0x9C, 0x12, 0x8F
            db 0x15, 0x96, 0x16, 0xB9, 0x11, 0x8E, 0, 0
; the six cycles (docs/plans/floppy-flipper/art/PALETTE.md): base index,
; length, turn (+1 = down the indices, 0FFh = up), phase, the doubled run
fp_cyc:     db 184, 16, 1,    0
            dw 0
            db 200, 8,  0FFh, 0
            dw 0
            db 208, 8,  1,    0
            dw 0
            db 216, 8,  0FFh, 0
            dw 0
            db 224, 8,  0FFh, 0
            dw 0
            db 232, 8,  0FFh, 0
            dw 0
fp_n_pal:   db 'EHPAL.BIN', 0
fp_n_tbl:   db 'EHTBL.BIN', 0

; what the host reads back (in the image, so the map names them)
fp_frames:  dw 0                    ; frames shown
fp_line:    dw 0                    ; the view's top line
fp_vel:     dw 0
fp_dir:     db 0
fp_unroll:  db 0
fp_cycon:   db 0
fp_wait:    db 0
fp_step:    db 0
fp_res:     db '?'                  ; K ran, N no Mode X, M mode refused, F a file

fp_tpl:
    dw 120, 90, FP_CONT_W + 2, FP_CONT_H + TITLE_H + 2
    dw fp_ttl, fp_cls
    OS88_CLASS fp_cls, 0, PAINT, fp_paint, ONKEY, fp_onkey
fp_ttl:     db 'Flipper probe 1', 0
fp_legend:  dw fp_l1, fp_l2, 0
fp_l1:      db 'Enter: the table, scrolled. Esc ends.', 0
fp_l2:      db '0-4 speed  U/L writer  C cycles', 0

    align 2, db 0
    OS88_BSS 12 + FSI_SIZE + FSEQ_SIZE + 768 + FP_CYCCOL * 6 + FP_CHUNK
    OS88_IMAGE_END
fp_caps     equ os88_image_end      ; word: OSAPI_FSX_CAPS's mask
fp_wx       equ fp_caps + 2         ; word: the window's content corner
fp_wy       equ fp_wx + 2
fp_vo       equ fp_wy + 2           ; word: the upload's VRAM offset
fp_n        equ fp_vo + 2           ; word: lines in the chunk
fp_info     equ fp_n + 4            ; FSI_SIZE
fp_cur      equ fp_info + FSI_SIZE  ; the read's cursor
fp_pal      equ fp_cur + FSEQ_SIZE  ; 768: the palette as loaded
fp_dbl      equ fp_pal + 768        ; the cycles' doubled runs
fp_buf      equ fp_dbl + FP_CYCCOL * 6 ; a chunk of the picture
