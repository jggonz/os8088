; =============================================================================
; os8088 - apps/regulus/rrtest.asm - REGULUS RUN, Wave 0's THROWAWAY W2 module
;
; It proves load -> bind -> far call -> compose -> present on every adapter,
; and is deleted when R3D takes slot W2: a filled box bounces round the view,
; drawn into COMPOSE from the tick counter, with the two rectangles it
; touched (where it was, where it is) in the dirty list. Its INIT also asks
; the spine for a tone and a random word, which is the service path.
; =============================================================================
    cpu 8086                        ; (t_asmrules wants the directive in the file)
%include "rrabi.inc"

    RR_MODULE RRM_TW2, RRS_W2
        RR_VERB tw_init             ; 0 INIT
        RR_VERB tw_ok               ; 1 EXIT
        RR_VERB tw_ok               ; 2 INFO
        RR_VERB tw_ok               ; 3 SELFTEST
        RR_VERB tw_draw             ; 4 RRV_W2_DRAW
    RR_VERBS_END

%define G(x) (rr_ctx + RRC_GEOM + (x))
TW_BW       equ 4                   ; the box: COMPOSE bytes wide...
TW_BH       equ 16                  ; ...and rows tall

tw_init:
    mov es, [rr_ctx + RRC_COMPOSE]  ; an empty list and a black view
    xor di, di
    xor ax, ax
    mov cx, RR_COMPOSE_KB * 512
    rep stosw
    mov [tw_have], al
    mov bx, 880                     ; a short tone: the spine's service path
    mov cx, 2
    RR_SVC RRSV_TONE
    RR_SVC RRSV_RAND
    mov bx, ax
    RR_SVC RRSV_TRACE               ; ...and its answer, left where rrprobe
tw_ok:                              ; can read it
    xor ax, ax                      ; (CF = 0)
    retf

; RRV_W2_DRAW - DX = the tick counter
tw_draw:
    cmp byte [G(RRG_MODE)], RRG_NOMODE
    je tw_ok
    mov [tw_t], dx
    mov es, [rr_ctx + RRC_COMPOSE]
    cmp byte [tw_have], 0
    je .new
    mov ax, [tw_x]                  ; AL = x, AH = y: the old box, to black
    xor bl, bl
    call tw_box
.new:
    mov ax, [tw_t]
    mov cx, [G(RRG_VSTRIDE)]
    sub cx, TW_BW
    call tw_tri
    mov [tw_nx], al
    mov ax, [tw_t]
    mov cx, [G(RRG_VH)]
    sub cx, TW_BH
    call tw_tri
    mov [tw_nx + 1], al
    mov bl, 0FFh                    ; white - and colour 2 of the four on a
    cmp byte [G(RRG_FMT)], RRF_2BPP ; CGA, to show the format is read
    jne .ink
    mov bl, 0AAh
.ink:
    mov ax, [tw_nx]
    call tw_box
    mov di, RRD_RECT                ; THE DIRTY LIST, rewritten every frame
    xor cl, cl
    cmp byte [tw_have], 0
    je .one
    mov ax, [tw_x]
    stosw
    mov ax, TW_BW | (TW_BH << 8)
    stosw
    inc cl
.one:
    mov ax, [tw_nx]
    mov [tw_x], ax
    stosw
    mov ax, TW_BW | (TW_BH << 8)
    stosw
    inc cl
    xor ch, ch                      ; (no dust)
    mov [es:RRD_NRECT], cx
    mov byte [tw_have], 1
    jmp tw_ok

; tw_tri - AX = t, CX = a range (> 0) -> AL = a triangle wave of t, 0..range
tw_tri:
    xor dx, dx
    mov bx, cx
    shl bx, 1
    div bx
    mov ax, dx
    cmp ax, cx
    jbe .k
    sub ax, bx
    neg ax
.k:
    ret

; tw_box - AL = x (bytes), AH = y (rows), BL = the fill; ES = COMPOSE
tw_box:
    mov cl, al
    xor ch, ch
    mov al, ah
    xor ah, ah
    mul word [G(RRG_VSTRIDE)]
    add ax, RR_COMP_PIX
    add ax, cx
    mov di, ax
    mov dx, TW_BH
.r:
    mov cx, TW_BW
    mov al, bl
    rep stosb
    add di, [G(RRG_VSTRIDE)]
    sub di, TW_BW
    dec dx
    jnz .r
    ret

; --- bss ---------------------------------------------------------------------
tw_t        equ rr_image_end + 0
tw_x        equ rr_image_end + 2    ; db x, db y: where the box was drawn
tw_nx       equ rr_image_end + 4    ; db x, db y: where it goes
tw_have     equ rr_image_end + 6
    RR_MODULE_END 7
