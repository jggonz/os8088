; =============================================================================
; os8088 - apps/regulus/rrstcx.inc - THE WAY INTO THE STATION CORE (slot M6,
; REGULUS-SPEC 19.13.3), assembled into each caller (STN, TLK): one thunk an
; entry of rrstcj.inc, named as the core names the routine, so a caller's
; `call st_tput` is unchanged. A thunk is five bytes, a far call through the
; caller's own pointer to the entry's row of the core's jump table (`call
; <routine>` and `retf` there), and a near return:
;
;   st_tput:  call far [stc_fp + 4 * n]
;             ret
;
; stc_fp is the caller's BSS (STC_FPAT: a dword an entry), made by stc_bind
; from the context block's RRC_STC (the spine's: the jump table's offset and
; slot M6's CODE segment, 0:0 while M6 is empty) whenever the segment moved -
; stc_bind is the first thing of the caller's FRAME, and no other verb calls
; the core. Kept cheap on purpose: the core is entered a few hundred times
; at a screen's open (19.13.3 counts them), so a crossing is the far call
; and two returns, nothing more.
; =============================================================================
stc_fp      equ STC_FPAT
%assign stc_i 0
%macro STC_E 1
%1:
    call far [stc_fp + 4 * stc_i]
    ret
 %assign stc_i stc_i + 1
%endmacro
%include "rrstcj.inc"
    STC_ENTRIES
STC_N       equ stc_i

; stc_bind - stc_fp made afresh if RRC_STC's segment is not the one it holds
; (a door, a mode set, a real-mode bracket on kern_mega: rule 4). Keeps every
; register (a frame verb's DX and CX are the counters).
stc_bind:
    push ax
    mov ax, [rr_ctx + RRC_STC + 2]
    cmp ax, [stc_fp + 2]
    je .r
    push bx
    push cx
    push dx
    mov dx, [rr_ctx + RRC_STC]  ; (the jump table: an entry 4 bytes)
    mov bx, stc_fp
    mov cx, STC_N
.l:
    mov [bx], dx
    mov [bx + 2], ax
    add dx, 4
    add bx, 4
    loop .l
    pop dx
    pop cx
    pop bx
.r:
    pop ax
    ret
