; =============================================================================
; os8088 - apps/regulus/rrstub.asm - REGULUS RUN, Wave 0's THROWAWAY X1 stub
;
; It proves a second slot and a load / unload / reload at run time (the M key,
; or rrprobe's load and unload), and stands where DBG will: while it is
; loaded the spine's taps are live. At the tap after the renderer's stage it
; blinks a marker in the view's top left corner; at the frame's end it answers
; any DBG mailbox command with 'ST' and its tap count - through the spine's
; segment in its context block, which is how DBG will reach the debug block.
; Deleted when DBG lands.
; =============================================================================
    cpu 8086                        ; (t_asmrules wants the directive in the file)
%include "rrabi.inc"

    RR_MODULE RRM_TX1, RRS_X1
        RR_VERB st_init             ; 0 INIT
        RR_VERB st_exit             ; 1 EXIT
        RR_VERB st_ok               ; 2 INFO
        RR_VERB st_ok               ; 3 SELFTEST
        RR_VERB st_tap              ; 4 RRV_X1_TAP
    RR_VERBS_END

%define G(x) (rr_ctx + RRC_GEOM + (x))
%define D(x) (RR_DBG_OFF + (x))
ST_MW       equ 2                   ; the marker: bytes wide...
ST_MH       equ 8                   ; ...and rows tall

st_init:
    mov bx, 'IN'
    jmp short st_say
st_exit:
    mov bx, 'EX'
st_say:
    RR_SVC RRSV_TRACE
st_ok:
    xor ax, ax                      ; (CF = 0)
    retf

; RRV_X1_TAP - AX = an RRT_*, DX = the tick counter
st_tap:
    inc word [st_taps]
    cmp ax, RRT_STAGE + 1           ; after the mode's second stage: W2's DRAW
    jne .end
    cmp byte [G(RRG_MODE)], RRG_NOMODE
    je st_ok
    mov es, [rr_ctx + RRC_COMPOSE]
    mov ax, 0FFFFh
    test dl, 8                      ; ~2 Hz
    jz .ink
    mov ax, 5555h
.ink:
    mov di, RR_COMP_PIX
    mov cx, ST_MH
.r:
    mov [es:di], ax
    add di, [G(RRG_VSTRIDE)]
    loop .r
    mov bl, [es:RRD_NRECT]          ; ...and its rectangle, after the
    cmp bl, RRD_MAXRECT             ; renderer's own
    jae st_ok
    xor bh, bh
    shl bx, 1
    shl bx, 1
    mov word [es:RRD_RECT + bx], 0
    mov word [es:RRD_RECT + bx + 2], ST_MW | (ST_MH << 8)
    inc byte [es:RRD_NRECT]
    jmp short st_ok
.end:
    cmp ax, RRT_FRAME_END
    jne st_ok
    mov es, [rr_ctx + RRC_SDS]      ; the spine's segment: the debug block
    cmp byte [es:D(RRMB_CMD)], RRMB_DBG0
    jb st_ok
    mov word [es:D(RRMB_RES0)], 'ST'
    mov ax, [st_taps]
    mov [es:D(RRMB_RES1)], ax
    mov byte [es:D(RRMB_CMD)], 0
    inc byte [es:D(RRMB_SEQ)]
    jmp short st_ok

; --- bss ---------------------------------------------------------------------
st_taps     equ rr_image_end + 0
    RR_MODULE_END 2
